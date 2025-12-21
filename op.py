import os
import re
import tkinter as tk
from tkinter import messagebox
from collections import defaultdict
import bisect

# ============================
#  Text Processing
# ============================

STOPWORDS = {
    'a','an','the','and','or','not','in','on','at','for','to','of','is','are',
    'was','were','be','by','with','as','that','this','these','those','it'
}

TOKEN_RE = re.compile(r"[A-Za-z]+")

def preprocess(text):
    text = text.lower()
    tokens = TOKEN_RE.findall(text)
    return [t for t in tokens if t not in STOPWORDS]


# ============================
#  Load Multiple Files (NO GUI)
# ============================

def load_documents(file_list):
    """
    file_list: list of file paths
    return: {doc_id: content}
    """
    docs = {}
    for i, path in enumerate(file_list, start=1):
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            docs[f"{i}:{os.path.basename(path)}"] = f.read()
    return docs


# ============================
#  B-Tree (Correct & Stable)
# ============================

class BTreeNode:
    def __init__(self, t, leaf=True):
        self.t = t
        self.keys = []
        self.children = []
        self.leaf = leaf


class BTree:
    def __init__(self, t=2):
        self.t = t
        self.root = BTreeNode(t)

    def search(self, key, node=None):
        node = node or self.root
        i = bisect.bisect_left(node.keys, key)
        if i < len(node.keys) and node.keys[i] == key:
            return True
        if node.leaf:
            return False
        return self.search(key, node.children[i])

    def insert(self, key):
        r = self.root
        if len(r.keys) == 2 * self.t - 1:
            s = BTreeNode(self.t, leaf=False)
            s.children.append(r)
            self._split_child(s, 0)
            self.root = s
            self._insert_nonfull(s, key)
        else:
            self._insert_nonfull(r, key)

    def _insert_nonfull(self, node, key):
        if node.leaf:
            bisect.insort(node.keys, key)
        else:
            i = bisect.bisect_left(node.keys, key)
            if len(node.children[i].keys) == 2 * self.t - 1:
                self._split_child(node, i)
                if key > node.keys[i]:
                    i += 1
            self._insert_nonfull(node.children[i], key)

    def _split_child(self, parent, i):
        t = self.t
        y = parent.children[i]
        z = BTreeNode(t, leaf=y.leaf)

        parent.keys.insert(i, y.keys[t - 1])
        parent.children.insert(i + 1, z)

        z.keys = y.keys[t:]
        y.keys = y.keys[:t - 1]

        if not y.leaf:
            z.children = y.children[t:]
            y.children = y.children[:t]


# ============================
#  Inverted Index
# ============================

def build_inverted_index(docs):
    index = defaultdict(dict)
    tree = BTree(t=2)

    for doc_id, text in docs.items():
        tokens = preprocess(text)
        for tok in tokens:
            index.setdefault(tok, {})
            index[tok][doc_id] = index[tok].get(doc_id, 0) + 1
            if not tree.search(tok):
                tree.insert(tok)

    return index, tree


# ============================
#  GUI Visualizer (Scrollable)
# ============================

class Visualizer:
    def __init__(self, tree, index):
        self.tree = tree
        self.index = index
        self.positions = {}
        self.x_counter = 0

        self.root = tk.Tk()
        self.root.title("B-Tree Inverted Index")

        self.canvas = tk.Canvas(self.root, bg="white", scrollregion=(0,0,5000,5000))
        self.hbar = tk.Scrollbar(self.root, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.vbar = tk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.canvas.yview)

        self.canvas.config(xscrollcommand=self.hbar.set, yscrollcommand=self.vbar.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.vbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.hbar.pack(side=tk.BOTTOM, fill=tk.X)

        self.compute_positions(tree.root)
        self.draw()

    def compute_positions(self, node, depth=0):
        if node.leaf:
            x = self.x_counter
            self.x_counter += 1
            self.positions[id(node)] = (x, depth)
        else:
            for c in node.children:
                self.compute_positions(c, depth + 1)
            xs = [self.positions[id(c)][0] for c in node.children]
            self.positions[id(node)] = (sum(xs) / len(xs), depth)

    def to_pixel(self, x, depth):
        return 120 + x * 170, 90 + depth * 120

    def draw(self):
        self.canvas.delete("all")
        self._draw_links(self.tree.root)
        self._draw_nodes(self.tree.root)

    def _draw_links(self, node):
        x, d = self.positions[id(node)]
        px, py = self.to_pixel(x, d)
        for c in node.children:
            cx, cd = self.positions[id(c)]
            cpx, cpy = self.to_pixel(cx, cd)
            self.canvas.create_line(px, py, cpx, cpy)
            self._draw_links(c)

    def _draw_nodes(self, node):
        x, d = self.positions[id(node)]
        px, py = self.to_pixel(x, d)
        text = " | ".join(node.keys)
        w = max(80, len(text) * 7)

        r = self.canvas.create_rectangle(px-w/2, py-20, px+w/2, py+20, fill="#eef")
        t = self.canvas.create_text(px, py, text=text)

        self.canvas.tag_bind(r, "<Button-1>", lambda e, n=node: self.show(n))
        self.canvas.tag_bind(t, "<Button-1>", lambda e, n=node: self.show(n))

        for c in node.children:
            self._draw_nodes(c)

    def show(self, node):
        msg = ""
        for k in node.keys:
            msg += f"{k} → {self.index.get(k, {})}\n"
        messagebox.showinfo("Posting List", msg)

    def run(self):
        self.root.mainloop()


# ============================
#  MAIN (STATIC FILE LIST)
# ============================

if __name__ == "__main__":

    FILES = [
        "Music_Genres_and_Trends.txt",
        "Cryptocurrency_Basics_and_Adoption.txt",
        "AI_in_Creativity_and_Entertainment.txt"
    ]

    docs = load_documents(FILES)
    index, tree = build_inverted_index(docs)
    Visualizer(tree, index).run()

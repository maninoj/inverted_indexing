import os
import re
import json
import tkinter as tk
from collections import defaultdict
from tkinter import messagebox
from conf import direct

# ============================
#  Text Utilities
# ============================

STOPWORDS = {
    'a','an','the','and','or','not','in','on','at','for','to','of','is','are','was','were','be',
    'by','with','as','that','this','these','those','it'
}

TOKENIZER = re.compile(r"[A-Za-z0-9]+")


def normalize_text(text):
    return text.lower()


def tokenize(text):
    return TOKENIZER.findall(text)


# Simple stemmer (numbers ignored now)
try:
    from nltk.stem import PorterStemmer
    _stemmer = PorterStemmer()
    def _stem(w):
        if w.isdigit():
            return None   # ignore numbers completely
        return _stemmer.stem(w)
except Exception:
    def _stem(w):
        if w.isdigit():
            return None
        for suf in ("ing","ed","es","s","ly"):
            if w.endswith(suf) and len(w) > len(suf) + 2:
                return w[:-len(suf)]
        return w


def preprocess(text):
    text = normalize_text(text)
    tokens = tokenize(text)
    cleaned = []
    for t in tokens:
        if t in STOPWORDS:
            continue
        stemmed = _stem(t)
        if stemmed is None:
            continue
        cleaned.append(stemmed)
    return cleaned


# ============================
#  READ SINGLE FILE
# ============================

def load_single_file(path):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"File not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    return {1: content}


# ============================
#  B-Tree
# ============================

class Node:
    def __init__(self, order, leaf=True):
        self.order = order
        self.keys = []
        self.children = []
        self.leaf = leaf


class BTree:
    def __init__(self, order=2):
        self.order = order
        self.root = Node(order)

    def search(self, key, node=None):
        node = node or self.root
        i = 0
        while i < len(node.keys) and key > node.keys[i]:
            i += 1
        if i < len(node.keys) and node.keys[i] == key:
            return True
        if node.leaf:
            return False
        return self.search(key, node.children[i])

    def split(self, parent, idx):
        order = self.order
        child = parent.children[idx]
        new = Node(order, child.leaf)

        parent.keys.insert(idx, child.keys[order - 1])
        parent.children.insert(idx + 1, new)

        new.keys = child.keys[order:]
        child.keys = child.keys[:order - 1]

        if not child.leaf:
            new.children = child.children[order:]
            child.children = child.children[:order]

    def insert(self, key):
        root = self.root
        if len(root.keys) == 2 * self.order - 1:
            new_root = Node(self.order, leaf=False)
            new_root.children.append(root)
            self.split(new_root, 0)
            self.root = new_root
            self._insert_nonfull(new_root, key)
        else:
            self._insert_nonfull(root, key)

    def _insert_nonfull(self, node, key):
        if node.leaf:
            node.keys.append(key)
            node.keys.sort()
        else:
            i = len(node.keys) - 1
            while i >= 0 and key < node.keys[i]:
                i -= 1
            i += 1
            if len(node.children[i].keys) == 2 * self.order - 1:
                self.split(node, i)
                if key > node.keys[i]:
                    i += 1
            self._insert_nonfull(node.children[i], key)


# ============================
#  Inverted Index Builder
# ============================

def build_inverted_index(docs):
    index = defaultdict(lambda: defaultdict(int))
    tree = BTree(order=2)

    for doc_id, text in docs.items():
        tokens = preprocess(text)
        for tok in tokens:
            index[tok][doc_id] += 1
            if not tree.search(tok):
                tree.insert(tok)
    return index, tree


# ============================
#  GUI Viewer (Expanded full-tree view)
# ============================

class Visualizer:
    def __init__(self, tree, index):
        self.tree = tree
        self.index = index
        self.positions = {}
        self.x_counter = 0

        self.root = tk.Tk()
        self.root.title("B-Tree Visualizer")
        self.canvas = tk.Canvas(self.root, bg="white", width=1000, height=600)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        self.compute_positions(tree.root)
        self.redraw()

    def compute_positions(self, node, depth=0):
        if node.leaf:
            x = self.x_counter
            self.x_counter += 1
            self.positions[id(node)] = (x, depth)
        else:
            for ch in node.children:
                self.compute_positions(ch, depth + 1)
            xs = [self.positions[id(c)][0] for c in node.children]
            self.positions[id(node)] = (sum(xs) / len(xs), depth)

    def redraw(self):
        self.canvas.delete("all")
        self.draw_links(self.tree.root)
        self.draw_nodes(self.tree.root)

    def to_pixel(self, log_x, depth):
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        return 60 + log_x * 140, 60 + depth * 100

    def draw_links(self, node):
        x_log, depth = self.positions[id(node)]
        x, y = self.to_pixel(x_log, depth)
        for child in node.children:
            cx_log, cdepth = self.positions[id(child)]
            cx, cy = self.to_pixel(cx_log, cdepth)
            self.canvas.create_line(x, y, cx, cy)
            self.draw_links(child)

    def draw_nodes(self, node):
        x_log, depth = self.positions[id(node)]
        x, y = self.to_pixel(x_log, depth)
        text = ",".join(node.keys)
        w = max(60, len(text) * 8)
        h = 30
        rect = self.canvas.create_rectangle(x - w/2, y - h/2, x + w/2, y + h/2, fill="#eef")
        label = self.canvas.create_text(x, y, text=text)

        self.canvas.tag_bind(rect, "<Button-1>", lambda e, n=node: self.on_click(n))
        self.canvas.tag_bind(label, "<Button-1>", lambda e, n=node: self.on_click(n))

        for c in node.children:
            self.draw_nodes(c)

    def on_click(self, node):
        msg = ""
        for k in node.keys:
            msg += f"{k} → {dict(self.index.get(k, {}))}\n"
        messagebox.showinfo("Postings", msg or "No data")

    def run(self):
        self.root.mainloop()

# ============================
#  MAIN
# ============================

if __name__ == "__main__":

    FILE_PATH = direct

    docs = load_single_file(FILE_PATH)
    index, tree = build_inverted_index(docs)

    with open("index_output.json", "w", encoding="utf-8") as f:
        json.dump({k: dict(v) for k, v in index.items()}, f, ensure_ascii=False, indent=2)

    Visualizer(tree, index).run()

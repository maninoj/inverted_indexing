import os
import re
import json
import tkinter as tk
from collections import defaultdict
from tkinter import messagebox

# ============================
#  Text Utilities
# ============================

STOPWORDS = {
    'a','an','the','and','or','not','in','on','at','for','to','of','is','are','was','were','be',
    'by','with','as','that','this','these','those','it'
}

TOKENIZER = re.compile(r"[A-Za-z0-9]+")

def normalize(text):
    return text.lower()

def tokenize(text):
    return TOKENIZER.findall(text)

# ============================
#  Stemmer (numbers ignored)
# ============================

try:
    from nltk.stem import PorterStemmer
    _ps = PorterStemmer()
    def stem(w):
        if w.isdigit():
            return None
        return _ps.stem(w)
except Exception:
    def stem(w):
        if w.isdigit():
            return None
        for suf in ("ing","ed","es","s","ly"):
            if w.endswith(suf) and len(w) > len(suf) + 2:
                return w[:-len(suf)]
        return w

# ============================
#  Load Multiple Files
# ============================

def load_files(paths):
    docs = {}
    for p in paths:
        if not os.path.isfile(p):
            raise FileNotFoundError(p)
        with open(p, "r", encoding="utf-8") as f:
            docs[os.path.basename(p)] = f.read()
    return docs

# ============================
#  Preprocess with Positions
# ============================

def preprocess_with_positions(text):
    text = normalize(text)
    tokens = tokenize(text)

    result = []
    pos = 0
    for t in tokens:
        if t in STOPWORDS:
            pos += 1
            continue
        s = stem(t)
        if s:
            result.append((s, pos))
        pos += 1
    return result

# ============================
#  B-Tree
# ============================

class Node:
    def __init__(self, t, leaf=True):
        self.t = t
        self.keys = []
        self.children = []
        self.leaf = leaf

class BTree:
    def __init__(self, t=2):
        self.t = t
        self.root = Node(t)

    def search(self, k, node=None):
        node = node or self.root
        i = 0
        while i < len(node.keys) and k > node.keys[i]:
            i += 1
        if i < len(node.keys) and k == node.keys[i]:
            return True
        if node.leaf:
            return False
        return self.search(k, node.children[i])

    def split_child(self, parent, i):
        t = self.t
        y = parent.children[i]
        z = Node(t, y.leaf)

        parent.keys.insert(i, y.keys[t-1])
        parent.children.insert(i+1, z)

        z.keys = y.keys[t:]
        y.keys = y.keys[:t-1]

        if not y.leaf:
            z.children = y.children[t:]
            y.children = y.children[:t]

    def insert(self, k):
        r = self.root
        if len(r.keys) == 2*self.t - 1:
            s = Node(self.t, False)
            s.children.append(r)
            self.split_child(s, 0)
            self.root = s
            self._insert_nonfull(s, k)
        else:
            self._insert_nonfull(r, k)

    def _insert_nonfull(self, x, k):
        i = len(x.keys) - 1
        if x.leaf:
            x.keys.append(k)
            x.keys.sort()
        else:
            while i >= 0 and k < x.keys[i]:
                i -= 1
            i += 1
            if len(x.children[i].keys) == 2*self.t - 1:
                self.split_child(x, i)
                if k > x.keys[i]:
                    i += 1
            self._insert_nonfull(x.children[i], k)

# ============================
#  Build Index + Tree
# ============================

def build_index(docs):
    index = defaultdict(lambda: defaultdict(list))
    tree = BTree(t=2)

    for fname, text in docs.items():
        terms = preprocess_with_positions(text)
        for term, pos in terms:
            index[term][fname].append(pos)
            if not tree.search(term):
                tree.insert(term)

    return index, tree

# ============================
#  Tree Visualizer (Scrollable)
# ============================

class Visualizer:
    def __init__(self, tree, index):
        self.tree = tree
        self.index = index
        self.pos = {}
        self.x = 0

        self.root = tk.Tk()
        self.root.title("B-Tree Visualizer")

        self.canvas = tk.Canvas(self.root, bg="white", scrollregion=(0,0,5000,5000))
        self.canvas.pack(fill=tk.BOTH, expand=True)

        sx = tk.Scrollbar(self.root, orient=tk.HORIZONTAL, command=self.canvas.xview)
        sy = tk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.canvas.yview)
        sx.pack(side=tk.BOTTOM, fill=tk.X)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.configure(xscrollcommand=sx.set, yscrollcommand=sy.set)

        self.compute(self.tree.root)
        self.draw()

    def compute(self, node, d=0):
        if node.leaf:
            self.pos[id(node)] = (self.x, d)
            self.x += 1
        else:
            for c in node.children:
                self.compute(c, d+1)
            xs = [self.pos[id(c)][0] for c in node.children]
            self.pos[id(node)] = (sum(xs)/len(xs), d)

    def draw(self):
        self.canvas.delete("all")
        self._draw_links(self.tree.root)
        self._draw_nodes(self.tree.root)

    def _draw_links(self, node):
        x,y = self._px(node)
        for c in node.children:
            cx,cy = self._px(c)
            self.canvas.create_line(x,y,cx,cy)
            self._draw_links(c)

    def _draw_nodes(self, node):
        x,y = self._px(node)
        text = ", ".join(node.keys)
        w = max(80, len(text)*9)
        h = 35
        r = self.canvas.create_rectangle(x-w/2,y-h/2,x+w/2,y+h/2,fill="#e6ecff")
        t = self.canvas.create_text(x,y,text=text)
        self.canvas.tag_bind(r,"<Button-1>",lambda e,n=node:self.click(n))
        self.canvas.tag_bind(t,"<Button-1>",lambda e,n=node:self.click(n))
        for c in node.children:
            self._draw_nodes(c)

    def _px(self,node):
        lx, d = self.pos[id(node)]
        return 100 + lx*180, 100 + d*140

    def click(self,node):
        msg = ""
        for k in node.keys:
            msg += f"{k} → {dict(self.index[k])}\n"
        messagebox.showinfo("Postings", msg)

    def run(self):
        self.root.mainloop()

# ============================
#  MAIN
# ============================

if __name__ == "__main__":

    FILES = [
        "Music_Genres_and_Trends.txt",
        "Cryptocurrency_Basics_and_Adoption.txt",
        "AI_in_Creativity_and_Entertainment.txt"
    ]

    docs = load_files(FILES)
    index, tree = build_index(docs)

    with open("inverted_index.json","w",encoding="utf-8") as f:
        json.dump(index,f,ensure_ascii=False,indent=2)

    Visualizer(tree, index).run()

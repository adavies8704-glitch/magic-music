import random
import tkinter as tk
from tkinter import filedialog, messagebox

import licensing


def make_codes(n: int) -> list[str]:
    serials = set()
    while len(serials) < n:
        serials.add(f"{random.randint(100000, 999999)}")
    return [licensing.generate(s) for s in sorted(serials)]


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Music Downloader — Code Generator")
        root.geometry("560x460")

        top = tk.Frame(root, padx=12, pady=10)
        top.pack(fill="x")

        tk.Label(top, text="How many codes?").pack(side="left")
        self.count = tk.IntVar(value=10)
        tk.Spinbox(top, from_=1, to=9999, textvariable=self.count, width=8).pack(side="left", padx=8)
        tk.Button(top, text="Generate", command=self.generate).pack(side="left", padx=6)

        self.text = tk.Text(root, wrap="none", font=("Consolas", 11))
        self.text.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        bottom = tk.Frame(root, padx=12, pady=10)
        bottom.pack(fill="x")
        tk.Button(bottom, text="Copy all", command=self.copy).pack(side="left")
        tk.Button(bottom, text="Save to file…", command=self.save).pack(side="left", padx=8)
        tk.Button(bottom, text="Clear", command=self.clear).pack(side="left")

    def generate(self) -> None:
        n = max(1, int(self.count.get()))
        codes = make_codes(n)
        self.text.delete("1.0", "end")
        self.text.insert("end", "\n".join(codes))

    def copy(self) -> None:
        data = self.text.get("1.0", "end-1c")
        if not data.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(data)
        messagebox.showinfo("Copied", f"{len(data.splitlines())} codes copied.")

    def save(self) -> None:
        data = self.text.get("1.0", "end-1c")
        if not data.strip():
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            initialfile="codes.txt",
                                            filetypes=[("Text files", "*.txt")])
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(data)
            messagebox.showinfo("Saved", f"Saved to {path}")

    def clear(self) -> None:
        self.text.delete("1.0", "end")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
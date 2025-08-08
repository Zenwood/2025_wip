import os
import json
import tkinter as tk
from tkinter import filedialog, ttk, messagebox
import openpyxl

def create_directory_tree():
    root = tk.Tk()
    root.withdraw()

    selected_directory = filedialog.askdirectory(title="Select the top directory")
    if not selected_directory:
        messagebox.showinfo("Info", "No directory selected. Exiting.")
        return

    tree_window = tk.Toplevel()
    tree_window.title(f"Directory Tree: {os.path.basename(selected_directory)}")
    tree_window.geometry("800x600")

    tree = ttk.Treeview(tree_window, show="tree")
    tree.pack(side="left", fill="both", expand=True)

    scrollbar = ttk.Scrollbar(tree_window, orient="vertical", command=tree.yview)
    scrollbar.pack(side="right", fill="y")
    tree.configure(yscrollcommand=scrollbar.set)

    directory_data = {}

    def build_tree_dict(path):
        tree_dict = {}
        try:
            for item_name in sorted(os.listdir(path)):
                item_path = os.path.join(path, item_name)
                if os.path.isdir(item_path):
                    tree_dict[item_name] = build_tree_dict(item_path)
                else:
                    tree_dict[item_name] = None
        except PermissionError:
            pass
        return tree_dict

    def insert_node(parent_item, path):
        try:
            for item_name in sorted(os.listdir(path)):
                item_path = os.path.join(path, item_name)
                if os.path.isdir(item_path):
                    node = tree.insert(parent_item, "end", text=item_name, open=False)
                    tree.insert(node, "end", text="dummy")
                else:
                    tree.insert(parent_item, "end", text=item_name)
        except PermissionError:
            pass

    def on_node_open(event):
        item_id = tree.focus()
        children = tree.get_children(item_id)
        if len(children) == 1 and tree.item(children[0], "text") == "dummy":
            tree.delete(children[0])

            path_parts = []
            temp_id = item_id
            while temp_id:
                path_parts.insert(0, tree.item(temp_id, "text"))
                temp_id = tree.parent(temp_id)
            full_path = os.path.join(selected_directory, *path_parts)

            insert_node(item_id, full_path)

    tree.bind("<<TreeviewOpen>>", on_node_open)

    insert_node("", selected_directory)
    directory_data[os.path.basename(selected_directory)] = build_tree_dict(selected_directory)

    def flatten_dict(data, parent_path=[], paths=[]):
        """Recursively flattens the nested directory dictionary into a list of full paths."""
        for key, value in data.items():
            current_path = parent_path + [key]
            if value is None:
                paths.append(current_path)
            else:
                flatten_dict(value, current_path, paths)
        return paths

    def export_to_excel():
        export_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx")],
            title="Save directory tree as Excel"
        )

        if not export_path:
            return

        try:
            # Flatten the nested directory data
            file_paths = flatten_dict(directory_data)
            
            if not file_paths:
                messagebox.showinfo("Info", "No files to export.")
                return

            # Create a new workbook and select the active worksheet
            workbook = openpyxl.Workbook()
            worksheet = workbook.active
            
            # Determine the maximum depth of the directory tree
            max_depth = max(len(path) for path in file_paths)
            
            # Write the headers
            headers = [f"Level {i+1}" for i in range(max_depth)]
            worksheet.append(headers)

            # Write the file paths to the worksheet
            for path in file_paths:
                row_data = path + [""] * (max_depth - len(path))
                worksheet.append(row_data)

            # Save the workbook
            workbook.save(export_path)
            messagebox.showinfo("Success", f"Directory tree exported to:\n{export_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save Excel file:\n{e}")

    export_button = ttk.Button(tree_window, text="Export to Excel", command=export_to_excel)
    export_button.pack(side="bottom", pady=10)

    tree_window.mainloop()

if __name__ == "__main__":
    create_directory_tree()
    
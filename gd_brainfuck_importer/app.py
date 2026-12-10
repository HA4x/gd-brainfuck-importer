
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import Counter

from .gd_objects import serialize_gd_objects
from .converter import convert_triggers
from .level_builder import build_level_from_triggers


class ImporterApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("GD Brainfuck Importer")
        self.geometry("850x600")
        self.minsize(650, 450)

        self.data = None
        self.converted_objects = []

        self.create_interface()

    def create_interface(self):
        main = ttk.Frame(self, padding=15)
        main.pack(fill="both", expand=True)

        ttk.Label(
            main,
            text="GD Brainfuck Importer",
            font=("Segoe UI", 20, "bold")
        ).pack(anchor="w")

        ttk.Label(
            main,
            text="Importa tus programas exportados desde gd-brainfuck-web."
        ).pack(anchor="w", pady=(0, 15))

        buttons = ttk.Frame(main)
        buttons.pack(fill="x", pady=5)

        ttk.Button(
            buttons,
            text="Abrir JSON",
            command=self.open_json
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons,
            text="Pegar JSON",
            command=self.paste_json
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons,
            text="Ver información",
            command=self.show_info
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons,
            text="Previsualizar conversión",
            command=self.preview_conversion
        ).pack(side="left", padx=3)

        ttk.Button(
            buttons,
            text="Generar contenido del nivel",
            command=self.generate_level_file
        ).pack(side="left", padx=3)

        self.preview = tk.Text(
            main,
            font=("Consolas", 10),
            wrap="word"
        )
        self.preview.pack(fill="both", expand=True, pady=10)

        self.status = tk.StringVar(value="Esperando JSON...")

        ttk.Label(
            main,
            textvariable=self.status,
            relief="sunken"
        ).pack(fill="x")

    def load_data(self, content):
        data = json.loads(content)

        if not isinstance(data, dict):
            raise ValueError("La raíz del JSON debe ser un objeto.")

        if data.get("format") != "gd-brainfuck-triggers":
            raise ValueError("El formato JSON no es compatible.")

        if not isinstance(data.get("triggers"), list):
            raise ValueError("No se encuentra la lista de triggers.")

        self.data = data
        self.converted_objects = []

        self.preview.delete("1.0", "end")
        self.preview.insert(
            "1.0",
            json.dumps(data, indent=2, ensure_ascii=False)
        )

        self.status.set(
            f"Importado correctamente: "
            f"{len(data['triggers'])} triggers."
        )

    def open_json(self):
        path = filedialog.askopenfilename(
            filetypes=[("Archivos JSON", "*.json")]
        )

        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8-sig") as file:
                self.load_data(file.read())

        except Exception as error:
            messagebox.showerror("Error", str(error))

    def paste_json(self):
        try:
            self.load_data(self.clipboard_get())

        except Exception as error:
            messagebox.showerror("Error", str(error))

    def preview_conversion(self):
        if self.data is None:
            messagebox.showinfo(
                "Conversión",
                "Primero importa un JSON."
            )
            return

        try:
            self.converted_objects = convert_triggers(
                self.data["triggers"]
            )

            output = []

            output.append("OBJETOS CONVERTIDOS")
            output.append("=" * 50)
            output.append("")

            for index, obj in enumerate(
                self.converted_objects,
                start=1
            ):
                output.append(f"Objeto {index}: {obj}")

            serialized = serialize_gd_objects(
                self.converted_objects
            )

            output.append("")
            output.append("=" * 50)
            output.append("TEXTO SERIALIZADO")
            output.append("=" * 50)
            output.append("")
            output.append(serialized)

            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", "\n".join(output))

            self.status.set(
                f"Conversión completada: "
                f"{len(self.converted_objects)} objetos."
            )

        except Exception as error:
            messagebox.showerror(
                "Error de conversión",
                f"No se pudo convertir el JSON:\n\n{error}"
            )

    def generate_level_file(self):
        if self.data is None:
            messagebox.showinfo(
                "Generar nivel",
                "Primero importa un JSON."
            )
            return

        try:
            level_content = build_level_from_triggers(
                self.data["triggers"]
            )

            path = filedialog.asksaveasfilename(
                title="Guardar contenido del nivel",
                defaultextension=".txt",
                initialfile="gd-level-objects.txt",
                filetypes=[("Archivo de texto", "*.txt")]
            )

            if not path:
                return

            with open(path, "w", encoding="utf-8") as file:
                file.write(level_content)

            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", level_content)

            self.status.set(
                f"Contenido generado: "
                f"{len(self.data['triggers'])} objetos."
            )

            messagebox.showinfo(
                "Generación completada",
                f"Se ha guardado el contenido del nivel en:\n{path}\n\n"
                "Este archivo contiene los objetos serializados. "
                "Todavía no es un archivo de nivel importable directamente."
            )

        except Exception as error:
            messagebox.showerror(
                "Error al generar",
                f"No se pudo generar el contenido:\n\n{error}"
            )

    def show_info(self):
        if self.data is None:
            messagebox.showinfo(
                "Información",
                "Primero importa un JSON."
            )
            return

        triggers = self.data["triggers"]
        counts = Counter(t["type"] for t in triggers)

        info = (
            f"Triggers: {len(triggers)}\n"
            f"Pickup: {counts.get('Pickup', 0)}\n"
            f"Spawn: {counts.get('Spawn', 0)}\n"
            f"Count: {counts.get('Count', 0)}\n"
            f"Grupos: {len(self.data.get('groups', []))}\n"
            f"Items: {len(self.data.get('items', []))}\n"
            f"Advertencias: {len(self.data.get('warnings', []))}"
        )

        messagebox.showinfo(
            "Información del programa",
            info
        )


if __name__ == "__main__":
    ImporterApp().mainloop()


from pathlib import Path
import base64
import gzip
import xml.etree.ElementTree as ET

from .save_manager import decode_save_file

save_path = (
    Path.home()
    / "AppData"
    / "Local"
    / "GeometryDash"
    / "CCLocalLevels.dat"
)

xml_data = decode_save_file(save_path)
root = ET.fromstring(xml_data)

# Buscar el diccionario del nivel IMPORTER TEST.
level_dict = None

for dictionary in root.iter("d"):
    children = list(dictionary)

    for index in range(len(children) - 1):
        if (
            children[index].tag == "k"
            and children[index].text == "k2"
            and children[index + 1].text == "IMPORTER TEST"
        ):
            level_dict = dictionary
            break

    if level_dict is not None:
        break

if level_dict is None:
    print("No se encontró el nivel.")
    raise SystemExit(1)

# Extraer el valor de k4.
children = list(level_dict)
k4_data = None

for index in range(len(children) - 1):
    if children[index].tag == "k" and children[index].text == "k4":
        k4_data = children[index + 1].text
        break

if not k4_data:
    print("No se encontró k4.")
    raise SystemExit(1)

# Decodificar Base64 y GZIP.
encoded = k4_data.encode("ascii")
encoded += b"=" * (-len(encoded) % 4)

compressed = base64.urlsafe_b64decode(encoded)
decoded = gzip.decompress(compressed)

content = decoded.decode("utf-8")

print("K4 DESCODIFICADO CORRECTAMENTE")
print("=" * 50)
print("Tamaño original:", len(k4_data))
print("Tamaño descodificado:", len(decoded))

# Separar los datos del editor de los objetos.
if ";" in content:
    editor_data, objects_data = content.split(";", 1)
else:
    editor_data = content
    objects_data = ""

objects = [obj for obj in objects_data.split(";") if obj]

print("Tamaño de los datos del editor:", len(editor_data))
print("Objetos existentes:", len(objects))

print("\nINICIO DE LOS DATOS DEL EDITOR:")
print(editor_data[:500])

print("\nOBJETOS EXISTENTES:")
print(objects_data[:500])

# Guardar una copia de lectura para analizarla.
output_dir = Path("output")
output_dir.mkdir(exist_ok=True)

output_file = output_dir / "importer-test-k4-decoded.txt"
output_file.write_text(content, encoding="utf-8")

print("\nCopia de análisis guardada en:")
print(output_file.resolve())

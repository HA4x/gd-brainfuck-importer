#!/usr/bin/env bash
# Construye el paquete .deb (Architecture: all) de gd-brainfuck-importer.
#
#   packaging/build_deb.sh [CARPETA_DEL_CÓDIGO] [CARPETA_DE_SALIDA]
#
# El paquete es Python puro (solo biblioteca estándar + tkinter): se instala en
# /usr/lib/python3/dist-packages con tres comandos en /usr/bin y una entrada en
# el menú de aplicaciones. Necesita dpkg-deb (Debian, Ubuntu, Linux Mint…).
set -euo pipefail

SRC="$(cd "${1:-.}" && pwd)"
OUT="$(mkdir -p "${2:-dist}" && cd "${2:-dist}" && pwd)"
PKG=gd-brainfuck-importer
VERSION="$(sed -n 's/^version = "\(.*\)"$/\1/p' "$SRC/pyproject.toml")"
[ -n "$VERSION" ] || { echo "No se encontró la versión en pyproject.toml" >&2; exit 1; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
ROOT="$WORK/$PKG"
mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/lib/python3/dist-packages" "$ROOT/usr/bin" \
         "$ROOT/usr/share/applications" "$ROOT/usr/share/doc/$PKG"

cp -r "$SRC/gd_brainfuck_importer" "$ROOT/usr/lib/python3/dist-packages/"
find "$ROOT/usr/lib/python3/dist-packages" -name __pycache__ -type d -prune -exec rm -rf {} +

launcher() {  # nombre módulo
    cat > "$ROOT/usr/bin/$1" <<EOF
#!/usr/bin/python3
from gd_brainfuck_importer.$2 import main

raise SystemExit(main())
EOF
    chmod 755 "$ROOT/usr/bin/$1"
}
launcher gd-brainfuck-importer-gui app
launcher gd-brainfuck-dat dat_cli
launcher gd-brainfuck-importer cli

cat > "$ROOT/usr/share/applications/$PKG.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=GD Brainfuck Importer
Comment=Importa programas Brainfuck, niveles y objetos en guardados de Geometry Dash
Exec=gd-brainfuck-importer-gui
Icon=applications-games
Terminal=false
Categories=Utility;Game;
EOF

cp "$SRC/README.md" "$ROOT/usr/share/doc/$PKG/README.md"

SIZE="$(du -sk "$ROOT/usr" | cut -f1)"
cat > "$ROOT/DEBIAN/control" <<EOF
Package: $PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-tk
Installed-Size: $SIZE
Maintainer: HA4x <119738702+HA4x@users.noreply.github.com>
Homepage: https://github.com/HA4x/gd-brainfuck-importer
Description: importador de programas Brainfuck y niveles para Geometry Dash
 Importa en CCLocalLevels.dat programas generados con gd-brainfuck-web
 (Brainfuck o pseudocódigo), niveles completos de otro guardado y objetos,
 triggers y grupos entre niveles. Los programas importados funcionan en
 Geometry Dash 2.2 (verificado jugando). Nunca modifica el guardado original
 sin confirmación y valida cada archivo que escribe.
EOF

# Compila los .pyc al instalar y los borra al desinstalar.
cat > "$ROOT/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v py3compile >/dev/null 2>&1; then
    py3compile -p gd-brainfuck-importer /usr/lib/python3/dist-packages/gd_brainfuck_importer || true
fi
EOF
cat > "$ROOT/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
find /usr/lib/python3/dist-packages/gd_brainfuck_importer -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
EOF
chmod 755 "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/prerm"

DEB="$OUT/${PKG}_${VERSION}_all.deb"
dpkg-deb --build --root-owner-group "$ROOT" "$DEB"
echo "$DEB"

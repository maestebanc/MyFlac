#!/usr/bin/env bash
# Construye el paquete .rpm de MyFlac. Requiere rpmbuild (paquete "rpm-build" o "rpm-tools").
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOPDIR="$REPO_ROOT/packaging/build/rpmbuild"
OUT_DIR="$REPO_ROOT/packaging/dist"

mkdir -p "$TOPDIR"/{BUILD,RPMS,SOURCES,SPECS,SRPMS,BUILDROOT}

# Sin etiqueta de distribución (.fc45…): un único paquete noarch, myflac-<versión>-1.noarch.rpm,
# válido para cualquier Fedora/openSUSE y con el mismo nombre que enlaza la web
MYFLAC_SRCDIR="$REPO_ROOT" rpmbuild --define "_topdir $TOPDIR" --define "dist %{nil}" \
    -bb "$REPO_ROOT/packaging/rpm/myflac.spec"

VERSION="$(python3 -c "import tomllib; print(tomllib.load(open('$REPO_ROOT/pyproject.toml', 'rb'))['project']['version'])")"
RPM_NAME="myflac-${VERSION}-1.noarch.rpm"

mkdir -p "$OUT_DIR"
cp "$TOPDIR/RPMS/noarch/$RPM_NAME" "$OUT_DIR/"
echo "Listo RPM: $OUT_DIR/$RPM_NAME"

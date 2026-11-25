"""Genera los stubs Python de protos/ en app/grpc_clients/generated/.

Uso: python -m scripts.generate_protos   (requiere grpcio-tools, incluido en requirements-dev.txt)
Ajusta las importaciones absolutas que produce grpc_tools para que funcionen dentro del paquete.
"""

import re
import sys
from pathlib import Path

from grpc_tools import protoc
from scripts.compact_case_bindings import compact_case_bindings

ROOT = Path(__file__).resolve().parent.parent
PROTOS = ROOT / "protos"
OUTPUT = ROOT / "app" / "grpc_clients" / "generated"


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / "__init__.py").write_text('"""Código generado por scripts/generate_protos.py. No editar."""\n', encoding="utf-8")
    files = sorted(str(p.name) for p in PROTOS.glob("*.proto"))
    args = ["protoc", f"-I{PROTOS}", f"--python_out={OUTPUT}", f"--pyi_out={OUTPUT}", f"--grpc_python_out={OUTPUT}", *files]
    if protoc.main(args) != 0:
        print("protoc falló.")
        return 1
    for generated in OUTPUT.glob("*_pb2*.py"):
        text = generated.read_text(encoding="utf-8")
        fixed = re.sub(r"^import (\w+_pb2) as", r"from . import \1 as", text, flags=re.MULTILINE)
        generated.write_text(fixed, encoding="utf-8")
    compact_case_bindings(OUTPUT)
    print(f"Stubs generados en {OUTPUT.relative_to(ROOT)}: {', '.join(files)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

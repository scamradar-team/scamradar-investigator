"""Enlaces de Cases basados en el descriptor oficial y anotaciones compactas."""
import re
from pathlib import Path

_BINDINGS = '"""Puente de Cases hacia enlaces propios basados en el descriptor."""\nfrom app.grpc_clients.case_bindings import (\n    CasesStub, CasesServicer, add_CasesServicer_to_server,\n)\n'


def compact_case_bindings(output: Path) -> None:
    """Conserva mensajes protoc y compacta los enlaces y declaraciones de Cases."""
    (output / "cases_pb2_grpc.py").write_text(_BINDINGS, encoding="utf-8")
    path = output / "cases_pb2.pyi"
    result, group = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^    [A-Za-z_]\w*: ", line):
            group.append(line.strip())
            if len(group) < 4:
                continue
        else:
            if group:
                result.append("    " + "; ".join(group))
                group = []
            result.append(line)
            continue
        result.append("    " + "; ".join(group))
        group = []
    if group:
        result.append("    " + "; ".join(group))
    path.write_text("\n".join(result) + "\n", encoding="utf-8")

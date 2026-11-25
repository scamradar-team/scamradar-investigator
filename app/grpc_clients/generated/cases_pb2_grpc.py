"""Puente de Cases hacia enlaces propios basados en el descriptor."""
from app.grpc_clients.case_bindings import (
    CasesStub, CasesServicer, add_CasesServicer_to_server,
)

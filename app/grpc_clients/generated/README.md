# Mensajes y puente de transporte

cases_pb2.py y cases_pb2.pyi contienen mensajes, enums y tipos del descriptor de cases.proto,
incluidos RetryInvestigationJobRequest y las fechas del trabajo. cases_pb2_grpc.py reexporta
los enlaces propios de app/grpc_clients/case_bindings.py, que sí se incluyen en cobertura.
reports_pb2.py, reports_pb2.pyi y reports_pb2_grpc.py proceden de reports.proto sin cambios.
__init__.py identifica el paquete. Regenerar con python -m scripts.generate_protos; el paso
compact_case_bindings conserva anotaciones y evita duplicar enlaces extensos.

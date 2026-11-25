"""Enlaces gRPC de Cases derivados del descriptor protobuf generado."""
import grpc
from app.grpc_clients.generated import cases_pb2 as messages

_SERVICE = messages.DESCRIPTOR.services_by_name["Cases"]


class CasesStub:
    def __init__(self, channel):
        for method in _SERVICE.methods:
            request = getattr(messages, method.input_type.name)
            response = getattr(messages, method.output_type.name)
            setattr(self, method.name, channel.unary_unary(
                f"/{_SERVICE.full_name}/{method.name}",
                request_serializer=request.SerializeToString,
                response_deserializer=response.FromString,
            ))


class CasesServicer:
    pass


def _unimplemented(self, request, context):
    context.abort(grpc.StatusCode.UNIMPLEMENTED, "Operación no implementada.")


for _method in _SERVICE.methods:
    setattr(CasesServicer, _method.name, _unimplemented)


def add_CasesServicer_to_server(servicer, server):
    handlers = {}
    for method in _SERVICE.methods:
        request = getattr(messages, method.input_type.name)
        response = getattr(messages, method.output_type.name)
        handlers[method.name] = grpc.unary_unary_rpc_method_handler(
            getattr(servicer, method.name), request_deserializer=request.FromString,
            response_serializer=response.SerializeToString,
        )
    server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler(_SERVICE.full_name, handlers),))

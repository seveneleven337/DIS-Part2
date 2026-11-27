import socket


def test_gateway_service_is_resolvable_on_docker_network():
    addresses = socket.getaddrinfo(
        "nginx",
        80,
        type=socket.SOCK_STREAM,
    )

    assert addresses
    assert any(address[4][0] for address in addresses)

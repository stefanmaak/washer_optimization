import random

from interface_service.backend import protocol_lines
from interface_service.models import TestRequest
from interface_service.sim.mock_chris import random_test
from interface_service.sim.settings import WashModelParameters
from interface_service.sim.wash_model import evaluate


def test_random_tests_are_valid_requests_and_spin_the_rotor():
    rng = random.Random(0)
    for _ in range(50):
        test = random_test(rng)
        request = TestRequest(**test)
        assert 5 <= request.n_washes <= 12
        lines = protocol_lines(request.protocol)
        assert any(line.startswith("rotormoveendless") for line in lines)
        assert evaluate(lines, WashModelParameters(), rng).loss >= 2.0


def test_limits():
    rng = random.Random(1)
    for _ in range(50):
        test = random_test(rng, max_washes=8, max_rpm=2000)
        assert 5 <= test["n_washes"] <= 8
        for line in protocol_lines(test["protocol"]):
            if line.startswith("rotormoveendless"):
                assert abs(int(line.split()[1])) <= 2000

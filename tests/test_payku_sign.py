from hif.services.payku import sign

# Vector oficial de https://docs.payku.com (sección "Firma"): mismo resultado en PHP y JS.
PRIVATE = "fe551abcef62fcf002dc598922e68f0a"
EXPECTED = "c9c86202b1246f6ebeb080d08b3b99a22d36d0e8cffb7fd4e65af0fea4dd12bb"
DATA = {
    "email": "johndoe@example.com",
    "name": "John Doe",
    "phone": "923122312",
    "address": "Moneda 101",
    "country": "Chile",
    "region": "Metropolitana",
    "city": "Santiago",
    "postal_code": "850000",
}


def test_official_vector():
    assert sign("/api/suclient", DATA, PRIVATE) == EXPECTED


def test_nested_values_are_excluded():
    nested = {**DATA, "additional_parameters": {"parameter_1": "example", "parameter_2": "example 2"}}
    assert sign("/api/suclient", nested, PRIVATE) == EXPECTED


def test_key_order_does_not_matter():
    assert sign("/api/suclient", dict(reversed(list(DATA.items()))), PRIVATE) == EXPECTED

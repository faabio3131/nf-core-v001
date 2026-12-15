import pytest

from kordena_fiscal.xml.esocial import EVENTS, build, schema


@pytest.mark.parametrize("code", sorted(EVENTS))
def test_unsigned_or_wrong_scope(code: str) -> None:
    fields = {"ideEvento": {"tpAmb": "2"}, "ideEmpregador": {"nrInsc": "12345678"}}
    root = build(code, "ID" + "1" * 34, "12345678", fields)
    assert not schema(code).validate(root)
    with pytest.raises(ValueError, match="ESOCIAL_SCOPE"):
        build(code, "ID" + "1" * 34, "99999999", fields)
    fields["ideEvento"]["tpAmb"] = "1"
    with pytest.raises(ValueError, match="ESOCIAL_SCOPE"):
        build(code, "ID" + "1" * 34, "12345678", fields)

from main import ALPHABET, gen_code


def test_gen_code_do_dai():
    # mã mặc định phải dài 6 ký tự
    assert len(gen_code()) == 6


def test_gen_code_ky_tu_hop_le():
    # mọi ký tự phải nằm trong bảng chữ cái cho phép
    code = gen_code(50)
    assert all(c in ALPHABET for c in code)
import re


MAX_PAYMENT_ID = 9223372036854775807


PAYMENT_CODE_PATTERN = re.compile(
    r"(?<![A-Z0-9])"
    r"HLCOURSE[- ]?PAY[- ]?([0-9]+)"
    r"(?![A-Z0-9])"
)


def tao_ma_thanh_toan(payment_id):
    """
    Tạo mã chuyển khoản không chứa dấu gạch ngang.
    Tương thích với ngân hàng và ví điện tử.
    """

    if (
        type(payment_id) is not int
        or payment_id <= 0
        or payment_id > MAX_PAYMENT_ID
    ):
        raise ValueError("ID thanh toán không hợp lệ.")

    return f"HLCOURSEPAY{payment_id}"


def extract_payment_id(transfer_content):
    """
    Nhận diện mã thanh toán từ nội dung chuyển khoản.

    Hỗ trợ:
    - HLCOURSEPAY47
    - HLCOURSE-PAY-47
    - HLCOURSE PAY 47

    Chỉ chấp nhận một mã thanh toán duy nhất.
    """

    if not isinstance(transfer_content, str):
        return None

    matches = PAYMENT_CODE_PATTERN.findall(
        transfer_content.upper()
    )

    if len(matches) != 1:
        return None

    raw_id = matches[0]

    if len(raw_id) > 19:
        return None

    payment_id = int(raw_id)

    if (
        payment_id <= 0
        or payment_id > MAX_PAYMENT_ID
        or str(payment_id) != raw_id
    ):
        return None

    return payment_id
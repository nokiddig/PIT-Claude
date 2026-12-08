class ConflictError(Exception):
    """The record changed since the form was rendered (stale revision). Views answer 409."""

    def __init__(self, message="Báo cáo đã được người khác cập nhật. Tải lại trang để xem phiên bản mới nhất."):
        super().__init__(message)
        self.message = message


class BusinessRuleError(Exception):
    """A request that is well-formed but violates a business rule. Views show the message."""

    def __init__(self, message, field=None):
        super().__init__(message)
        self.message = message
        self.field = field

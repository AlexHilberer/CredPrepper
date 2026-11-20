"""Exception types shared by the data layer and the API error handler, defined at the lowest level."""


class UpdateConflict(Exception):
    pass


class DocumentTooLarge(ValueError):
    pass


class QuestionChanged(Exception):
    """The question was saved by someone else after this copy was read."""


class BudgetBlocked(Exception):
    """A model call was refused because the monthly spending limit is used up; the API answers it with 503."""

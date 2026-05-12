"""Custom exceptions used by eduDownload."""


class EduDownloadError(Exception):
    """Base exception for all eduDownload errors."""


class LoginFailedError(EduDownloadError):
    """Raised when login does not result in an authenticated session."""


class TokenNotFoundError(EduDownloadError):
    """Raised when the Moodle login token cannot be found."""


class CourseNotFoundError(EduDownloadError):
    """Raised when no courses can be parsed from the dashboard."""


class ResourceResolveError(EduDownloadError):
    """Raised when an activity cannot be resolved to downloadable files."""


class DownloadFailedError(EduDownloadError):
    """Raised when a file download fails."""


class UserAbortError(EduDownloadError):
    """Raised when the user cancels the CLI workflow."""

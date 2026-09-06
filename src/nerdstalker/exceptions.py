class NerdStalkerError(Exception):
    """Base exception for this project."""
    pass


class UserNotFoundError(NerdStalkerError):
    """Raised when the GitHub username doesn't exist."""
    pass


class RateLimitError(NerdStalkerError):
    """Raised when GitHub's rate limit is hit."""
    pass


class GitHubAPIError(NerdStalkerError):
    """Raised for any other non-200 response from the API."""
    pass
    
class EmptyRepositoryError(NerdStalkerError):
    """Raised when a repo exists but has no commits yet."""
    pass
    
class NetworkError(NerdStalkerError):
    """Raised when the network itself is unreachable, not a GitHub API error."""
    pass

class OperationCancelled(NerdStalkerError):
    """Raised when the user cancels an in-progress fetch or check."""
    pass

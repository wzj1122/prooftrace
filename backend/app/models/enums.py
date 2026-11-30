from enum import Enum


class ProjectRole(str, Enum):
    owner = "owner"
    editor = "editor"
    reviewer = "reviewer"
    viewer = "viewer"

from core.base_poster import BasePoster
from login.login_manager import LoginManager
from groups.group_poster import GroupPoster
from groups.group_joiner import GroupJoiner
from profile.profile_poster import ProfilePoster

class FacebookPoster(BasePoster, LoginManager, GroupPoster, GroupJoiner, ProfilePoster):
    pass

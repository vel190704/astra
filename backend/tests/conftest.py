"""Shared fixtures. Network access is blocked by pytest-socket (see pyproject addopts);
we also switch off Astropy's own download machinery so nothing even tries."""

from astropy.utils import iers
from astropy.utils.data import conf as astropy_data_conf

iers.conf.auto_download = False
iers.conf.auto_max_age = None
astropy_data_conf.allow_internet = False

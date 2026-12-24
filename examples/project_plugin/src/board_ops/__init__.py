"""Install this package to add the board project and its policies to Arranger."""

from arranger_core.configuration import ProjectConfig
from arranger_tasks import ProjectPlugin

from .config import K8sConf, TfConf
from .policies import quality

app = ProjectPlugin(project=ProjectConfig.from_conf(TfConf, K8sConf), tasks=(quality,))

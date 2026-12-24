"""Provider-neutral base for named environments in a project's K8sConf."""


class BasicServiceConf:
    """Base for per-service configuration classes."""


class BasicK8sConf:
    """Concrete environments declare TENANT and ALL_SERVICES."""

    ENVIRONMENT: str
    TENANT: str
    NAMESPACE: str | None = None
    ALL_SERVICES: list[str] | tuple[str, ...] | dict | None = None
    UI_SERVICES: tuple[str, ...] = ()
    CORE_SERVICES: tuple[str, ...] = ()
    SERVICE_OVERRIDES: dict = {}
    AUTO_DEPLOY_FROM_MAIN_BRANCH: bool = False
    AUTO_DEPLOY_EXCLUDED_SERVICES: tuple[str, ...] = ()
    LABELS: dict[str, str] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "ENVIRONMENT" not in vars(cls):
            cls.ENVIRONMENT = cls.__name__.lower()

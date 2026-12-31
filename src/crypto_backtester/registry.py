from collections.abc import Callable
from typing import Any

from pydantic import ConfigDict, ValidationError
from pydantic.dataclasses import dataclass

from crypto_backtester.exceptions import ConfigError


def block(cls: type) -> type:
    """
    Class decorator for the building blocks of a backtest. It makes a frozen dataclass, so a
    block cannot change during a backtest, and Pydantic checks the parameters against the type
    of each field.

    :param cls: class to decorate
    :type cls: type
    :return: the dataclass
    :rtype: type
    """
    config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)
    return dataclass(cls, frozen=True, config=config)


class Registry:
    """
    A registry is the phone book of a family of blocks: each class signs up under a short
    name, then the configuration can ask for it without knowing the class.

    :param family: kind of blocks listed, used in error messages
    :type family: str
    """

    def __init__(self, family: str):
        self.family = family
        self._classes: dict[str, type] = {}

    def register(self, name: str) -> Callable[[type], type]:
        """
        Class decorator that adds a class to the registry and leaves it unchanged.

        :param name: name used in the configuration
        :type name: str
        :return: the decorator to apply to the class
        :rtype: Callable[[type], type]
        :raises ValueError: if the name is already taken
        """

        def decorator(cls: type) -> type:
            if name in self._classes:
                raise ValueError(f"The {self.family} name {name!r} is already taken")
            self._classes[name] = cls
            return cls

        return decorator

    def create(self, name: str, params: dict[str, Any]) -> Any:
        """
        Build the block listed under a given name.

        :param name: name used in the configuration
        :type name: str
        :param params: arguments given to the class
        :type params: dict[str, Any]
        :return: a new instance of the class
        :rtype: Any
        :raises ConfigError: if the name is unknown or the arguments do not fit the class
        """
        if name not in self._classes:
            available = ", ".join(sorted(self._classes))
            raise ConfigError(f"Unknown {self.family} {name!r}, choose among: {available}")
        try:
            return self._classes[name](**params)
        except ValidationError as error:
            raise ConfigError.from_validation(f"{self.family} {name!r}", error) from error

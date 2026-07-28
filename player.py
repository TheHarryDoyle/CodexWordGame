from settings import STARTING_HEALTH


class Player:
    def __init__(self):
        self.health = STARTING_HEALTH

    def reset(self):
        self.health = STARTING_HEALTH

    def take_damage(self, amount: int = 1):
        self.health = max(0, self.health - amount)

    @property
    def alive(self) -> bool:
        return self.health > 0

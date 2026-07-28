import random

import pygame

from settings import ARENA_LEFT, ARENA_RIGHT, ARENA_TOP, BASE_Y, BLUE, BOSS_READ_SECONDS, BRASS, CYAN, DARK_RED, GOLD, GREEN, PURPLE, RED, YELLOW


class Enemy:
    def __init__(self, question, round_number: int, boss: bool = False):
        self.question = question
        self.boss = boss
        self.enemy_type = "boss" if boss else random.choice(["basic", "fast", "armored"])
        lane_count = 5
        lane_width = (ARENA_RIGHT - ARENA_LEFT - 110) / (lane_count - 1)
        lane = random.randint(0, lane_count - 1)
        self.x = ARENA_LEFT + 55 + lane * lane_width + random.randint(-18, 18)
        self.y = ARENA_TOP - (120 if boss else random.randint(40, 180))
        base_speed = 0.45 + round_number * 0.045
        self.speed = base_speed
        self.radius = 46
        self.health = 1
        self.breached = False
        self.question_started_ms = pygame.time.get_ticks()

        if self.enemy_type == "fast":
            self.speed *= 1.45
            self.radius = 34
        elif self.enemy_type == "armored":
            self.health = 2
            self.radius = 48
            self.speed *= 0.82
        elif self.enemy_type == "boss":
            self.health = 3
            self.radius = 78
            self.speed *= 0.55

    def update(self):
        if self.breached:
            return
        if self.boss and self.read_seconds_remaining() > 0:
            return
        self.y += self.speed

    def read_seconds_remaining(self) -> int:
        elapsed = (pygame.time.get_ticks() - self.question_started_ms) / 1000
        return max(0, int(BOSS_READ_SECONDS - elapsed + 0.99))

    def reached_base(self) -> bool:
        return self.y + self.radius >= BASE_Y

    def damage(self, amount: int = 1) -> bool:
        self.health -= amount
        return self.health <= 0

    def punish_wrong_answer(self):
        self.speed *= 1.18

    def pin_at_base(self):
        self.breached = True
        self.y = BASE_Y - self.radius

    def draw(self, screen, font):
        color = RED
        if self.enemy_type == "fast":
            color = CYAN
        elif self.enemy_type == "armored":
            color = PURPLE
        elif self.enemy_type == "boss":
            color = DARK_RED

        center = (int(self.x), int(self.y))
        pygame.draw.circle(screen, (24, 18, 24), center, self.radius + 8)
        pygame.draw.circle(screen, color, center, self.radius)
        pygame.draw.circle(screen, YELLOW if self.boss else BLUE, center, self.radius, 3)
        pygame.draw.circle(screen, BRASS, center, max(8, self.radius // 3), 2)
        pygame.draw.line(screen, GOLD, (self.x - self.radius + 10, self.y), (self.x + self.radius - 10, self.y), 2)
        pygame.draw.line(screen, GOLD, (self.x, self.y - self.radius + 10), (self.x, self.y + self.radius - 10), 2)

        label = "BOSS" if self.boss else self.enemy_type.upper()
        text = font.render(label, True, GREEN if self.boss else (240, 240, 240))
        screen.blit(text, text.get_rect(center=(self.x, self.y - 8)))
        hp = font.render(f"HP {self.health}", True, (245, 245, 245))
        screen.blit(hp, hp.get_rect(center=(self.x, self.y + 18)))
        if self.breached:
            breach = font.render("BREACH", True, YELLOW)
            screen.blit(breach, breach.get_rect(center=(self.x, self.y + self.radius + 18)))

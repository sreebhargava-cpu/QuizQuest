from dataclasses import dataclass


@dataclass(frozen=True)
class World:
    id: str
    name: str
    subtitle: str
    description: str
    color: str
    level: int
    icon: str


WORLDS = (
    World("space", "Space Explorer", "TO THE STARS", "Planets, cosmic wonders, and the great beyond.", "#9f93ff", 1, "✦"),
    World("animals", "Animal Kingdom", "INTO THE WILD", "Meet the remarkable creatures of our planet.", "#78cfac", 1, "♧"),
    World("science", "Science Lab", "WONDER AT WORK", "Big discoveries start with little questions.", "#71c9ed", 1, "⚗"),
    World("world", "World Explorer", "BEYOND THE HORIZON", "Find your way through continents and cultures.", "#edbd7d", 1, "◎"),
    World("sports", "Sports Arena", "GAME ON", "A world of teamwork, movement, and milestones.", "#ed9ca7", 2, "⚑"),
    World("brain", "Brain Zone", "THINK A LITTLE BIGGER", "Patterns, numbers, and delightful brain teasers.", "#be9ce9", 2, "◇"),
)
WORLD_BY_ID = {world.id: world for world in WORLDS}
DIFFICULTIES = {1: "Explorer", 2: "Adventurer", 3: "Trailblazer"}
ACHIEVEMENTS = (
    ("first", "First steps", "Finish your first adventure.", "⚑"),
    ("streak", "On a roll", "Answer five questions correctly in a row.", "ϟ"),
    ("perfect", "Star student", "Complete an adventure with a perfect score.", "★"),
    ("daily", "Daily discoverer", "Complete a daily quest.", "☀"),
    ("worlds", "World wanderer", "Answer questions in all six worlds.", "◎"),
    ("knowledge", "Knowledge keeper", "Collect 25 discoveries.", "▤"),
    ("level5", "Trailblazer", "Reach level five.", "◇"),
    ("review", "Comeback kid", "Correct an answer in review mode.", "↻"),
)

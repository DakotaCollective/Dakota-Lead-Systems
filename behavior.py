# behavior.py

import time
import random


def delay(a, b):
    time.sleep(random.uniform(a, b))


def human_scroll(page):
    amount = random.randint(400, 1000)
    page.mouse.wheel(0, amount)


def random_scroll_session(page, steps_min, steps_max, pause_min, pause_max):
    steps = random.randint(steps_min, steps_max)

    for i in range(steps):
        human_scroll(page)

        if random.random() < 0.2:
            page.mouse.wheel(0, -random.randint(100, 300))

        wait_ms = random.randint(pause_min, pause_max)
        page.wait_for_timeout(wait_ms)

        print(f"Scroll {i+1}/{steps}")

def human_move(page):
    for _ in range(random.randint(3, 6)):
        x = random.randint(100, 1200)
        y = random.randint(100, 800)
        page.mouse.move(x, y)
        page.wait_for_timeout(random.randint(200, 800))
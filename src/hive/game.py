import random

from .noise import Noise
from .utils import SIZE, TURNS

DIRS = {
    'stay':  ( 0,  0),
    'left':  (-1,  0),
    'right': ( 1,  0),
    'up':    ( 0, -1),
    'down':  ( 0,  1)
}

PLAYERS = 4

class Game:
    def __init__(self, id=0):
        self.id = id
        self.turn = 0
        self.started = False

        self.players = []
        self.hives   = []
        self.flowers = []
        self.walls   = []

    def find_open(self):
        nums = set(p['num'] for p in self.players)
        free = [n for n in range(PLAYERS) if n not in nums]

        return free[0] if free else None

    def add_player(self, p_id, num=None):
        if num is None:
            num = self.find_open()

        self.players.append({
            'id': p_id,
            'num': num,

            'x': None,
            'y': None,

            'last_x': None,
            'last_y': None,

            'moved': False,

            'pollen': 0
        })

    def remove_player(self, p_id):
        self.players = [p for p in self.players if p['id'] != p_id]

    def joined(self):
        return len(self.players) == PLAYERS

    def try_start(self):
        if self.joined() and not self.started:
            self.start()

            return True

        return False

    def start(self):
        self.init_players()
        self.create_walls()
        self.create_flowers()

        self.started = True
        self.turn = 1

    def init_players(self):
        locs = [
            (3, 3),
            (SIZE - 1 - 3, 3),
            (3, SIZE - 1 - 3),
            (SIZE - 1 - 3, SIZE - 1 - 3)
        ]

        for player in self.players:
            x, y = locs[player['num']]

            player['x'] = player['last_x'] = x
            player['y'] = player['last_y'] = y

            self.hives.append({
                'player': player['id'],
                'x': x,
                'y': y,
                'pollen': 0
            })

    def create_walls(self):
        noise = Noise()
        scale = 1.0 / SIZE

        for y in range(1, SIZE // 2):
            for x in range(1, SIZE // 2):
                sample = noise.sample(x * 4 * scale, y * 4 * scale)

                if sample <= 0.6 or self.taken(x, y):
                    continue

                fx = SIZE - x - 1
                fy = SIZE - y - 1

                self.walls.append({'x': x, 'y': y})
                self.walls.append({'x': fx, 'y': y})
                self.walls.append({'x': x, 'y': fy})
                self.walls.append({'x': fx, 'y': fy})

    def create_flowers(self):
        for _ in range(random.randint(3, 4)):
            x = random.randint(0, SIZE // 2 - 1)
            y = random.randint(0, SIZE // 2 - 1)

            while self.taken(x, y):
                x = random.randint(0, SIZE // 2 - 1)
                y = random.randint(0, SIZE // 2 - 1)

            fx = SIZE - x - 1
            fy = SIZE - y - 1

            self.flowers.append({'x': x, 'y': y, 'pollen': 0})
            self.flowers.append({'x': fx, 'y': y, 'pollen': 0})
            self.flowers.append({'x': x, 'y': fy, 'pollen': 0})
            self.flowers.append({'x': fx, 'y': fy, 'pollen': 0})

    def taken(self, x, y):
        check = lambda os: any(
            o for o in os
            if o['x'] == x and o['y'] == y
        )

        hive   = check(self.hives)
        flower = check(self.flowers)
        wall   = check(self.walls)

        return hive or flower or wall

    def reset(self):
        self.turn = 0
        self.started = False

        self.players = []
        self.hives   = []
        self.flowers = []
        self.walls   = []

    def player(self, p_id):
        return next(
            (p for p in self.players if p['id'] == p_id),
            None
        )

    def move(self, p_id, dir):
        if dir not in DIRS:
            return False

        player = self.player(p_id)

        if player is None or player['moved']:
            return False

        dx, dy = DIRS[dir]

        x = player['x'] + dx
        y = player['y'] + dy

        if 0 <= x < SIZE and 0 <= y < SIZE and not self.blocked(x, y):
            player['x'] = x
            player['y'] = y

        player['moved'] = True

        return True

    def blocked(self, x, y):
        return any(
            w for w in self.walls
            if w['x'] == x and w['y'] == y
        )

    def moves_done(self):
        return all(p['moved'] for p in self.players)

    def reset_moved(self):
        for player in self.players:
            player['moved'] = False

    def finish_turn(self):
        self.handle_flowers()
        self.handle_collisions()
        self.handle_hives()

        self.set_last_pos()

        if self.turn < TURNS:
            self.turn += 1

    def handle_flowers(self):
        for flower in self.flowers:
            flower['pollen'] += 1

        for player in self.players:
            x = player['x']
            y = player['y']

            flower = next(
                (
                    f for f in self.flowers
                    if f['x'] == x and f['y'] == y
                ),
                None
            )

            if not flower:
                continue

            player['pollen'] += flower['pollen']
            flower['pollen'] = 0

    def handle_collisions(self):
        pos = set((p['x'], p['y']) for p in self.players)

        for x, y in pos:
            players = [
                p for p in self.players
                if p['x'] == x and p['y'] == y
            ]

            hive = next(
                (
                    h for h in self.hives
                    if h['x'] == x and h['y'] == y
                ),
                None
            )

            if len(players) < 2 or not hive:
                continue

            for player in players:
                for other in players:
                    if player['num'] >= other['num']:
                        continue

                    h_player = hive['player']

                    if h_player == player['id']:
                        self.give_reset(other, player)
                    elif h_player == other['id']:
                        self.give_reset(player, other)

        pos = set((p['x'], p['y']) for p in self.players)

        for x, y in pos:
            players = [
                p for p in self.players
                if p['x'] == x and p['y'] == y
            ]

            pollens = [p['pollen'] for p in players]
            avg = int(sum(pollens) / len(pollens))

            for player in players:
                player['pollen'] = avg

    def give_reset(self, src, dest):
        dest['pollen'] += src['pollen']

        hive = next(
            h for h in self.hives
            if h['player'] == src['id']
        )

        src['x'] = hive['x']
        src['y'] = hive['y']
        src['pollen'] = 0

    def handle_hives(self):
        for player in self.players:
            x = player['x']
            y = player['y']

            hive = next(
                (
                    h for h in self.hives
                    if h['x'] == x and h['y'] == y
                ),
                None
            )

            if not hive:
                continue

            p_id = player['id']
            p_pollen = player['pollen']

            h_player = hive['player']
            h_pollen = hive['pollen']

            h_delta = p_pollen if p_id == h_player else -min(10, h_pollen)

            player['pollen'] = p_pollen + -h_delta
            hive['pollen'] = h_pollen + h_delta

    def set_last_pos(self):
        for player in self.players:
            player['last_x'] = player['x']
            player['last_y'] = player['y']

    def data(self, before_move=False):
        players = []

        for player in self.players:
            if before_move:
                x, y = player['last_x'], player['last_y']
            else:
                x, y = player['x'], player['y']

            players.append({
                'id': player['id'],
                'num': player['num'],
                'x': x,
                'y': y,
                'pollen': player['pollen']
            })

        return {
            'game': {
                'id': self.id,
                'turn': self.turn,
                'started': self.started
            },
            'players': players,
            'hives':   self.hives,
            'flowers': self.flowers,
            'walls':   self.walls
        }

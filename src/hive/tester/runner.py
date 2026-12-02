import copy
import random

from ..game import Game
from ..utils import TURNS, load_map

IDS = ['self', 'pollen', 'nectar', 'honey']
random.shuffle(IDS)

class Runner:
    def __init__(self, move_fn, copy, headless):
        self.move_fn = move_fn
        self.copy = copy

        if not headless:
            from .renderer import Renderer
            self.renderer = Renderer()
        else:
            self.renderer = None

        self.game = Game(1)

        for p_id in IDS:
            self.game.add_player(p_id)

        self.game.start()

        load_map(self.game.walls)

        if self.renderer:
            self.renderer.load(self.game)

    def turn(self):
        game = self.game

        if game.turn >= TURNS:
            return

        game.reset_moved()

        snapshot = copy.deepcopy(game.data(before_move=True))

        for player in snapshot['players']:
            data = copy.deepcopy(snapshot)

            plyr = [p for p in data['players'] if p['id'] == player['id']][0]
            plyr['hive'] = [h for h in data['hives'] if h['player'] == plyr['id']][0]

            local = data | {
                'self': plyr,
                'hive': plyr['hive']
            }

            if plyr['id'] == 'self':
                out = self.move_fn(local)
                print(f'> {out}')
            else:
                out = self.move_fn(local) if self.copy else self.bot(local)

            game.move(plyr['id'], out)

        game.finish_turn()

        if self.renderer:
            self.renderer.load(game)

    def bot(self, data):
        return random.choice(['stay', 'left', 'right', 'down', 'up'])

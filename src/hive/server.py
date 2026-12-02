import os
import json
import asyncio

from quart import Quart, websocket

from .game import Game, DIRS
from .utils import TURNS

GAMES = 5
SECS = 60

AUTH = os.environ.get('AUTH', '')

app = Quart(__name__)

games = {i: Game(i) for i in range(GAMES)}

players  = {}
watchers = []

timers = {}

lock = asyncio.Lock()

class Connection:
    def __init__(self):
        self.ws = websocket._get_current_object()

    async def send(self, data):
        await self.ws.send(json.dumps(data))

    async def error(self, msg):
        await self.send({'type': 'error', 'message': msg})

    async def close(self):
        await self.ws.close(1000)

async def players_send(game):
    msg = {'type': 'next', 'data': game.data(before_move=True)}

    await asyncio.gather(*[
        player.send(msg)
        for player in list(players.values())
        if player.game is game
    ])

async def watchers_send(game):
    data = game.data()

    await asyncio.gather(*[
        watcher.send(data)
        for watcher in list(watchers)
    ])

def schedule_next(game):
    cancel(game)

    timers[game.id] = asyncio.create_task(next_turn(game))

def cancel(game):
    task = timers.pop(game.id, None)

    if task and task is not asyncio.current_task():
        task.cancel()

async def next_turn(game):
    await asyncio.sleep(SECS / TURNS)

    async with lock:
        game.reset_moved()
        await players_send(game)

async def finish(game):
    cancel(game)

    before = game.turn

    game.finish_turn()

    await watchers_send(game)

    if game.started and game.turn > before:
        schedule_next(game)

def member(p_id):
    for game in games.values():
        if game.player(p_id):
            return game

    return None

class Player(Connection):
    def __init__(self, p_id, g_id):
        super().__init__()

        self.id = p_id
        self.g_id = g_id
        self.game = None

    async def start(self):
        if self.id in players:
            await self.error(f"error: socket for '{self.id}' already connected")
            await self.close()
            return

        players[self.id] = self

        if not await self.check_game():
            await self.join(self.g_id)

        if self.game:
            await self.listen()

    async def check_game(self):
        game = member(self.id)

        if not game:
            return False

        self.game = game

        player = game.player(self.id)

        if game.started and not player['moved']:
            await self.send({'type': 'next', 'data': game.data(before_move=True)})

        return True

    async def join(self, g_id):
        game = games[g_id]
        num = game.find_open()

        if num is None:
            await self.error(f"error: game '{g_id}' is full")
            players.pop(self.id, None)
            await self.close()
            return

        self.game = game

        game.add_player(self.id, num)

        await watchers_send(game)

        if game.try_start():
            schedule_next(game)

    async def listen(self):
        try:
            while True:
                body = await self.ws.receive()

                if body is None:
                    break

                await self.message(body)
        finally:
            await self.disconnect()

    async def message(self, body):
        msg = json.loads(body)
        type = msg.get('type')

        if type != 'move':
            await self.error(f"error: invalid message type '{type}'")
            return

        dir = msg.get('dir')

        if dir not in DIRS:
            await self.error(f"error: invalid direction '{dir}'")
            return

        async with lock:
            game = self.game

            if not game or not game.started:
                return

            if game.move(self.id, dir):
                await watchers_send(game)

            if game.moves_done():
                await finish(game)

    async def disconnect(self):
        players.pop(self.id, None)

        game = self.game

        if not game:
            return

        if game.player(self.id) and not game.started:
            game.remove_player(self.id)
            await watchers_send(game)

class Watcher(Connection):
    async def start(self):
        watchers.append(self)

        for game in games.values():
            await self.send(game.data())

        await self.listen()

    async def listen(self):
        try:
            while True:
                body = await self.ws.receive()

                if body is None:
                    break

                await self.message(body)
        finally:
            watchers.remove(self)

    async def message(self, body):
        msg = json.loads(body)
        type = msg.get('type')

        if type != 'reset':
            await self.error(f"error: invalid message type '{type}'")
            return

        g_id = int(msg['game'])
        game = games[g_id]

        async with lock:
            cancel(game)
            game.reset()
            await watchers_send(game)

            for player in list(players.values()):
                if player.game is game:
                    await player.close()

def authorized():
    return websocket.args.get('auth') == AUTH

@app.websocket('/play')
async def play():
    if not authorized():
        await Connection().error('error: client unauthorized')
        await websocket.close(1000)
        return

    p_id = websocket.args.get('id')
    g_id = websocket.args.get('game')

    if p_id is None or g_id is None:
        await Connection().error('error: player id or game not given')
        await websocket.close(1000)
        return

    g_id = int(g_id)

    if not 0 <= g_id < GAMES:
        await Connection().error('error: invalid game number')
        await websocket.close(1000)
        return

    await Player(p_id, g_id).start()

@app.websocket('/watch')
async def watch():
    if not authorized():
        await Connection().error('error: client unauthorized')
        await websocket.close(1000)
        return

    await Watcher().start()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))

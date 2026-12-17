import math
import time

from endstone.command import CommandSenderWrapper
from endstone.event import event_handler, PlayerInteractEvent


class QuakeWeaponListener:
    WEAPON_ID = "minecraft:iron_spear"
    SHOOT_COOLDOWN = 1.2
    MAX_RANGE = 60.0
    STEP = 0.50
    SHOOT_PARTICLE_EVERY = 3

    PLAYER_HALF_WIDTH = 0.85
    PLAYER_HEIGHT = 1.8
    HEADSHOT_MIN_Y = 1.55

    DAMAGE = 999.0

    SHOOT_PARTICLE = "minecraft:endrod"
    HEADSHOT_KILL_PARTICLE = "minecraft:obsidian_glow_dust_particle"
    NORMAL_KILL_PARTICLE = "minecraft:balloon_gas_particle"

    HEADSHOT_SOUND = "random.orb"
    NORMAL_KILL_SOUND = "random.orb"
    HEADSHOT_SOUND_PITCH = 0.65
    NORMAL_SOUND_PITCH = 1.35
    KILL_SOUND_VOLUME = 1.5
    KILL_SOUND_MIN_VOLUME = 1.5

    KILL_EFFECT_DURATION_TICKS = 28
    KILL_EFFECT_PERIOD_TICKS = 1

    RELOAD_BAR_SEGMENTS = 10
    RELOAD_BAR_FILLED = "\u25a0"
    RELOAD_BAR_EMPTY = "\u25a0"
    ACTIONBAR_KILL_MESSAGE_SECONDS = 0.85

    NON_BLOCKING = {
        "minecraft:air", "minecraft:cave_air", "minecraft:void_air",
        "minecraft:water", "minecraft:flowing_water",
        "minecraft:lava", "minecraft:flowing_lava",
        "minecraft:tallgrass", "minecraft:short_grass",
        "minecraft:seagrass", "minecraft:tall_seagrass",
        "minecraft:dark_oak_trapdoor", "minecraft:trapdoor",
        "minecraft:spruce_trapdoor", "minecraft:waxed_cooper_trapdoor",
        "minecraft:bamboo_trapdoor", "minecraft:birch_wall_sign",
        "minecraft:wall_sign", "minecraft:lantern", "minecraft:dark_oak_shelf",
        "minecraft:oak_fence", "minecraft:spruce_fence",
        "minecraft:spruce_stairs", "minecraft:spruce_slab",
        "minecraft:andesite_stairs", "minecraft:ladder",
        "minecraft:polished_cinnabar_slab", "minecraft:nether_brick_fence",
        "minecraft:waxed_exposed_copper_bars",
        "omniworlds:double_oak_sign",
    }

    def __init__(self, plugin, game):
        self.plugin = plugin
        self.game = game
        self.shoot_cooldowns = {}
        self.actionbar_priority_until = {}
        self.plugin.register_events(self)

    def now(self):
        return time.time()

    def is_on_cooldown(self, name):
        return (self.now() - self.shoot_cooldowns.get(name, 0.0)) < self.SHOOT_COOLDOWN

    def remaining_cooldown(self, name):
        return max(0.0, self.SHOOT_COOLDOWN - (self.now() - self.shoot_cooldowns.get(name, 0.0)))

    def get_item_identifier(self, item):
        if item is None:
            return None
        try:
            item_type = item.type
            if item_type is not None:
                try:
                    return str(item_type.id)
                except Exception:
                    return str(item_type)
        except Exception:
            pass
        try:
            return str(item.type)
        except Exception:
            return None

    def is_weapon_item(self, item):
        return self.get_item_identifier(item) == self.WEAPON_ID

    def get_event_item(self, event):
        try:
            if hasattr(event, "has_item") and callable(event.has_item):
                if event.has_item():
                    return event.item
        except Exception:
            pass
        try:
            return event.item
        except Exception:
            return None

    def get_main_hand(self, player):
        try:
            return player.inventory.item_in_main_hand
        except Exception:
            return None

    def get_direction(self, player):
        loc = player.location
        yaw = math.radians(loc.yaw)
        pitch = math.radians(loc.pitch)
        return (
            -math.sin(yaw) * math.cos(pitch),
            -math.sin(pitch),
            math.cos(yaw) * math.cos(pitch),
        )

    def is_block_blocking(self, dimension, x, y, z):
        try:
            block = dimension.get_block_at(math.floor(x), math.floor(y), math.floor(z))
            return str(block.type) not in self.NON_BLOCKING
        except Exception:
            return False

    def run_command(self, command):
        try:
            sender = CommandSenderWrapper(self.plugin.server.command_sender)
            self.plugin.server.dispatch_command(sender, command)
            return True
        except Exception:
            return False

    def send_actionbar(self, player, message):
        try:
            player.send_tip(message)
        except Exception:
            pass

    def is_actionbar_locked(self, name):
        return self.actionbar_priority_until.get(name, 0.0) > self.now()

    def lock_actionbar(self, name, seconds):
        self.actionbar_priority_until[name] = self.now() + seconds

    def send_reload_bar(self, player):
        if self.is_actionbar_locked(player.name):
            return
        progress = 1.0 - (self.remaining_cooldown(player.name) / self.SHOOT_COOLDOWN)
        progress = max(0.0, min(1.0, progress))
        filled = int(round(progress * self.RELOAD_BAR_SEGMENTS))
        empty = self.RELOAD_BAR_SEGMENTS - filled
        bar = (
            "\u00a77Reload \u00a78["
            + ("\u00a7a" + self.RELOAD_BAR_FILLED) * filled
            + ("\u00a74" + self.RELOAD_BAR_EMPTY) * empty
            + "\u00a78]"
        )
        self.send_actionbar(player, bar)

    def show_kill_actionbar(self, shooter, is_headshot):
        self.lock_actionbar(shooter.name, self.ACTIONBAR_KILL_MESSAGE_SECONDS)
        self.send_actionbar(shooter, "\u00a76Headshot!" if is_headshot else "\u00a7f+1 kill")

    def spawn_particle(self, particle, x, y, z):
        self.run_command(f"particle {particle} {x:.2f} {y:.2f} {z:.2f}")

    def play_kill_sound(self, killer, is_headshot):
        loc = killer.location
        sound = self.HEADSHOT_SOUND if is_headshot else self.NORMAL_KILL_SOUND
        pitch = self.HEADSHOT_SOUND_PITCH if is_headshot else self.NORMAL_SOUND_PITCH
        self.run_command(
            f'playsound {sound} "{killer.name}" {loc.x:.2f} {loc.y:.2f} {loc.z:.2f} '
            f"{self.KILL_SOUND_VOLUME:.2f} {pitch:.2f} {self.KILL_SOUND_MIN_VOLUME:.2f}"
        )

    def kill_effect_points(self, x, y, z):
        return [
            (x, y + 1.72, z), (x - 0.10, y + 1.66, z), (x + 0.10, y + 1.66, z),
            (x - 0.18, y + 1.46, z), (x, y + 1.46, z), (x + 0.18, y + 1.46, z),
            (x - 0.28, y + 1.20, z), (x + 0.28, y + 1.20, z), (x - 0.12, y + 1.00, z),
            (x, y + 1.00, z), (x + 0.12, y + 1.00, z), (x - 0.08, y + 0.66, z),
            (x + 0.08, y + 0.66, z), (x - 0.10, y + 0.34, z), (x + 0.10, y + 0.34, z),
        ]

    def spawn_kill_effect(self, x, y, z, is_headshot):
        particle = self.HEADSHOT_KILL_PARTICLE if is_headshot else self.NORMAL_KILL_PARTICLE
        for px, py, pz in self.kill_effect_points(x, y, z):
            self.spawn_particle(particle, px, py, pz)

    def can_shoot(self, player):
        match = self.game.match_of(player.name)
        return match is not None and match.get("started") and not match.get("ended")

    def is_same_match(self, a, b):
        return self.game.player_to_match.get(a.name) == self.game.player_to_match.get(b.name) is not None

    def hit_type(self, target, px, py, pz):
        loc = target.location
        if abs(loc.x - px) > self.PLAYER_HALF_WIDTH or abs(loc.z - pz) > self.PLAYER_HALF_WIDTH:
            return None
        rel_y = py - loc.y
        if rel_y < 0.0 or rel_y > self.PLAYER_HEIGHT:
            return None
        return "head" if rel_y >= self.HEADSHOT_MIN_Y else "body"

    def deal_damage(self, shooter, target, is_headshot):
        if not self.game.handle_weapon_kill(shooter.name, target.name, is_headshot):
            return
        loc = target.location
        self.spawn_kill_effect(loc.x, loc.y, loc.z, is_headshot)
        self.play_kill_sound(shooter, is_headshot)
        self.show_kill_actionbar(shooter, is_headshot)
        try:
            target.damage(self.DAMAGE)
        except Exception:
            self.run_command(f'kill "{target.name}"')

    def handle_shoot(self, player):
        if not self.can_shoot(player):
            return
        if self.is_on_cooldown(player.name):
            self.send_reload_bar(player)
            return
        self.shoot_cooldowns[player.name] = self.now()

        start = player.location
        dx, dy, dz = self.get_direction(player)
        hit_player = None
        is_headshot = False

        for i in range(1, int(self.MAX_RANGE / self.STEP) + 1):
            px = start.x + dx * i * self.STEP
            py = start.y + 1.5 + dy * i * self.STEP
            pz = start.z + dz * i * self.STEP

            if self.is_block_blocking(start.dimension, px, py, pz):
                break
            if i % self.SHOOT_PARTICLE_EVERY == 0:
                self.spawn_particle(self.SHOOT_PARTICLE, px, py, pz)

            for target in self.plugin.server.online_players:
                if target.name == player.name or not self.is_same_match(player, target):
                    continue
                kind = self.hit_type(target, px, py, pz)
                if kind is None:
                    continue
                hit_player, is_headshot = target, kind == "head"
                break
            if hit_player is not None:
                break

        if hit_player is not None:
            self.deal_damage(player, hit_player, is_headshot)

    @event_handler
    def on_player_interact(self, event: PlayerInteractEvent):
        player = event.player
        item = self.get_event_item(event) or self.get_main_hand(player)
        if not self.is_weapon_item(item):
            return
        if event.action in (PlayerInteractEvent.RIGHT_CLICK_AIR, PlayerInteractEvent.RIGHT_CLICK_BLOCK):
            self.handle_shoot(player)

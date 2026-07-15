import pygame
import random
import math


# Shared walk surface — characters and ground hazards sit on this line
GROUND_HEIGHT = 96


def content_offset_and_size(surface, alpha_threshold=20):
    """Return (ox, oy, w, h) of non-transparent pixels inside a surface."""
    try:
        alpha = pygame.surfarray.pixels_alpha(surface)
        mask = alpha.T > alpha_threshold
        del alpha
        ys, xs = mask.nonzero()
        if len(xs) == 0:
            return 0, 0, surface.get_width(), surface.get_height()
        x0, x1 = int(xs.min()), int(xs.max())
        y0, y1 = int(ys.min()), int(ys.max())
        return x0, y0, x1 - x0 + 1, y1 - y0 + 1
    except Exception:
        return 0, 0, surface.get_width(), surface.get_height()


def make_hitbox(rect, content, shrink_x=0.18, shrink_y=0.10):
    """Smaller hitbox from sprite layout (content inset + mild shrink)."""
    ox, oy, cw, ch = content
    hit = pygame.Rect(rect.x + ox, rect.y + oy, cw, ch)
    pad_x = max(1, int(hit.width * shrink_x))
    pad_y = max(1, int(hit.height * shrink_y))
    return hit.inflate(-pad_x * 2, -pad_y * 2)


def place_on_ground(rect, content, screen_height, ground_height=GROUND_HEIGHT):
    """Align the opaque bottom of a sprite to the ground surface."""
    _ox, oy, _cw, ch = content
    ground_y = screen_height - ground_height
    rect.y = ground_y - (oy + ch)
    return rect


class Button:
    def __init__(
        self,
        x, y, width, height, text,
        color=(255, 255, 255, 55),
        hover_color=(255, 255, 255, 110),
        text_color=(255, 255, 255),
        border_color=(255, 255, 255, 180),
        radius=14,
    ):
        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.border_color = border_color
        self.radius = radius
        self.is_hovered = False
        self.font = pygame.font.SysFont("impact", 32)

    def update(self, mouse_pos):
        self.is_hovered = self.rect.collidepoint(mouse_pos)

    def draw(self, surface):
        current = self.hover_color if self.is_hovered else self.color
        btn = pygame.Surface((self.rect.width, self.rect.height), pygame.SRCALPHA)
        pygame.draw.rect(btn, current, btn.get_rect(), border_radius=self.radius)
        pygame.draw.rect(btn, self.border_color, btn.get_rect(), width=2, border_radius=self.radius)
        surface.blit(btn, self.rect.topleft)

        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)

    def is_clicked(self, mouse_pos, mouse_clicked):
        return self.rect.collidepoint(mouse_pos) and mouse_clicked


class Player:
    CHARACTERS = ["Character 1", "Character 2", "Character 3"]

    def __init__(self, screen_width, screen_height, character_index=0):
        self.screen_height = screen_height
        self.frames = []
        self.frame_contents = []
        for i in range(4):
            try:
                img = pygame.image.load(f"assets/run_char{character_index}_{i}.png").convert_alpha()
            except Exception:
                img = pygame.image.load(f"assets/run_{i}.png").convert_alpha()

            width, height = img.get_size()
            scale = 200.0 / float(height) if height > 0 else 1.0
            frame = pygame.transform.scale(img, (int(width * scale), int(height * scale)))
            self.frames.append(frame)
            self.frame_contents.append(content_offset_and_size(frame))

        self.base_image = self.frames[0]
        self.rect = self.base_image.get_rect()
        self.rect.centerx = screen_width // 2
        self._content = self.frame_contents[0]
        place_on_ground(self.rect, self._content, screen_height)
        self.ground_y = self.rect.y

        self.velocity_y = 0.0
        self.gravity = 0.75
        self.jump_force = -16.5
        self.max_fall_speed = 14.0
        self.is_jumping = False
        self.is_running = True
        self.frame_count = 0
        self._current_frame = self.frames[0]

    def jump(self):
        if not self.is_jumping:
            self.velocity_y = self.jump_force
            self.is_jumping = True

    def get_hitbox(self):
        return make_hitbox(self.rect, self._content, shrink_x=0.20, shrink_y=0.08)

    def update(self):
        self.frame_count += 1
        self.velocity_y = min(self.velocity_y + self.gravity, self.max_fall_speed)
        self.rect.y += self.velocity_y

        if self.rect.y >= self.ground_y:
            self.rect.y = self.ground_y
            self.velocity_y = 0
            self.is_jumping = False

    def draw(self, surface):
        if self.is_running and not self.is_jumping:
            frame_idx = (self.frame_count // 6) % len(self.frames)
            current_frame = self.frames[frame_idx]
            self._content = self.frame_contents[frame_idx]
        elif self.is_jumping:
            current_frame = self.frames[2]
            self._content = self.frame_contents[2]
        else:
            current_frame = self.frames[0]
            self._content = self.frame_contents[0]

        self._current_frame = current_frame
        centerx = self.rect.centerx
        bottom = self.rect.bottom
        visual_rect = current_frame.get_rect(midbottom=(centerx, bottom))
        self.rect = visual_rect
        # Keep feet locked to the same ground after frame swap
        if not self.is_jumping:
            place_on_ground(self.rect, self._content, self.screen_height)
            self.ground_y = self.rect.y
        surface.blit(current_frame, self.rect.topleft)


# Minimum horizontal gap between any two hazards (ground or flying)
HAZARD_MIN_GAP = 320


def dodge_tier(score):
    """Every 70 points, hazards get harder to dodge."""
    return int(score) // 70


def speed_tier(score):
    """Every 80 points, scroll / hazard speed increases."""
    return int(score) // 80


def hazard_gap_for(score):
    # Shrink spacing each dodge tier (harder to weave between)
    return max(150, HAZARD_MIN_GAP - dodge_tier(score) * 30)


def hazard_speed_for(base_speed, score):
    return base_speed + speed_tier(score) * 1.25


def _spawn_x_clear(candidate_x, peer_xs, min_gap=HAZARD_MIN_GAP):
    return all(abs(candidate_x - px) >= min_gap for px in peer_xs)


class ObstacleManager:
    def __init__(self, screen_width, screen_height, image_path):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.image = pygame.image.load(image_path).convert_alpha()
        width, height = self.image.get_size()
        # Slightly taller presence so collisions read clearly on the ground
        scale = 140.0 / float(height) if height > 0 else 1.0
        self.image = pygame.transform.scale(self.image, (int(width * scale), int(height * scale)))
        self.content = content_offset_and_size(self.image)

        self.obstacles = []
        self.speed = 8
        # Start ready soon, but spaced from flying's later start
        self.spawn_timer = 0
        self.next_interval = random.randint(55, 85)

    def hazard_xs(self):
        return [obs["rect"].centerx for obs in self.obstacles]

    def spawn(self, peer_xs=None, score=0):
        peer_xs = peer_xs or []
        gap = hazard_gap_for(score)
        # Closer off-screen placement as difficulty rises
        near = max(40, 80 - dodge_tier(score) * 8)
        far = max(near + 80, 420 - dodge_tier(score) * 35)
        for _ in range(8):
            x = self.screen_width + random.randint(int(near), int(far))
            if _spawn_x_clear(x, peer_xs, min_gap=gap):
                break
        else:
            x = self.screen_width + gap + random.randint(120, 360)

        rect = self.image.get_rect()
        rect.x = x
        place_on_ground(rect, self.content, self.screen_height)
        self.obstacles.append({"rect": rect, "passed": False, "content": self.content})
        return rect.centerx

    def update(self, score, peer_xs=None):
        peer_xs = list(peer_xs or [])
        self.spawn_timer += 1
        gap = hazard_gap_for(score)
        current_speed = hazard_speed_for(self.speed, score)
        tier = dodge_tier(score)

        if self.spawn_timer >= self.next_interval:
            tentative = self.screen_width + max(80, 160 - tier * 12)
            if _spawn_x_clear(tentative, peer_xs + self.hazard_xs(), min_gap=gap):
                new_x = self.spawn(peer_xs + self.hazard_xs(), score=score)
                peer_xs.append(new_x)
                self.spawn_timer = 0
                # Harder dodge = shorter spawn windows
                lo = max(32, 70 - tier * 8)
                hi = max(lo + 15, 120 - tier * 10)
                self.next_interval = random.randint(int(lo), int(hi))
            else:
                self.spawn_timer = max(0, self.spawn_timer - max(8, 18 - tier))

        for obs in self.obstacles:
            obs["rect"].x -= current_speed

        self.obstacles = [obs for obs in self.obstacles if obs["rect"].right > 0]

    def draw(self, surface):
        for obs in self.obstacles:
            surface.blit(self.image, obs["rect"])

    def check_collision(self, player_hitbox):
        for obs in self.obstacles:
            # Mild shrink so ground contact reliably triggers game over
            obs_hitbox = make_hitbox(obs["rect"], obs["content"], shrink_x=0.15, shrink_y=0.05)
            if player_hitbox.colliderect(obs_hitbox):
                return True
        return False


class FlyingObjectManager:
    """Elegant floating cherry blossoms — soft pink hazards with golden centers."""

    def __init__(self, screen_width, screen_height, image_path=None):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.objects = []
        self.speed = 8
        self.spawn_timer = 0
        self.next_interval = random.randint(95, 140)
        self.frames = [self._make_blossom(i) for i in range(5)]
        self.contents = [content_offset_and_size(f) for f in self.frames]

    def _petal_shape(self, cx, cy, length, width, angle):
        """Single rounded petal pointing outward from center."""
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        tip_x = cx + cos_a * length
        tip_y = cy + sin_a * length
        perp = angle + math.pi / 2
        bx = math.cos(perp) * width * 0.5
        by = math.sin(perp) * width * 0.5
        base_l = (cx - cos_a * length * 0.22 - bx, cy - sin_a * length * 0.22 - by)
        base_r = (cx - cos_a * length * 0.22 + bx, cy - sin_a * length * 0.22 + by)
        mid_l = (cx + cos_a * length * 0.35 - bx * 0.7, cy + sin_a * length * 0.35 - by * 0.7)
        mid_r = (cx + cos_a * length * 0.35 + bx * 0.7, cy + sin_a * length * 0.35 + by * 0.7)
        return [base_l, mid_l, (tip_x, tip_y), mid_r, base_r]

    def _make_blossom(self, variant):
        size = 88
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        cx, cy = size // 2, size // 2

        palettes = [
            {"outer": (255, 120, 160), "inner": (255, 175, 200), "tip": (255, 230, 240),
             "glow": (255, 160, 190), "stamen": (255, 210, 80), "spark": (255, 255, 245)},
            {"outer": (240, 100, 145), "inner": (255, 155, 185), "tip": (255, 220, 235),
             "glow": (255, 140, 175), "stamen": (255, 200, 70), "spark": (255, 252, 240)},
            {"outer": (255, 135, 170), "inner": (255, 185, 210), "tip": (255, 235, 245),
             "glow": (255, 170, 200), "stamen": (255, 215, 95), "spark": (255, 255, 250)},
            {"outer": (230, 90, 130), "inner": (255, 145, 175), "tip": (255, 215, 228),
             "glow": (255, 130, 165), "stamen": (255, 195, 65), "spark": (255, 250, 238)},
            {"outer": (255, 110, 155), "inner": (255, 165, 195), "tip": (255, 225, 238),
             "glow": (255, 150, 185), "stamen": (255, 205, 85), "spark": (255, 255, 248)},
        ]
        c = palettes[variant % len(palettes)]
        petal_len = 26 + (variant % 3) * 2
        petal_w = 14 + (variant % 2) * 2
        rot_offset = variant * 0.18

        # Ambient glow halo
        for r, alpha in ((38, 22), (30, 38), (22, 52)):
            glow = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(glow, (*c["glow"], alpha), (cx, cy), r)
            surf.blit(glow, (0, 0))

        # Back petals (slightly smaller, darker — depth)
        for i in range(5):
            angle = rot_offset + i * (math.tau / 5) + 0.12
            pts = self._petal_shape(cx, cy, petal_len * 0.92, petal_w * 0.9, angle)
            pygame.draw.polygon(surf, (*c["outer"], 100), pts)

        # Main petals — layered for a soft gradient look
        for i in range(5):
            angle = rot_offset + i * (math.tau / 5)
            outer_pts = self._petal_shape(cx, cy, petal_len, petal_w, angle)
            inner_pts = self._petal_shape(cx, cy, petal_len * 0.78, petal_w * 0.62, angle)
            tip_pts = self._petal_shape(cx, cy, petal_len * 0.55, petal_w * 0.38, angle)

            pygame.draw.polygon(surf, (*c["outer"], 230), outer_pts)
            pygame.draw.polygon(surf, (*c["inner"], 210), inner_pts)
            pygame.draw.polygon(surf, (*c["tip"], 180), tip_pts)
            # Petal edge highlight
            tip = outer_pts[2]
            pygame.draw.circle(surf, (*c["spark"], 160), (int(tip[0]), int(tip[1])), 2)

        # Golden stamen cluster
        for i in range(6):
            sa = rot_offset + i * (math.tau / 6)
            sx = cx + math.cos(sa) * 4
            sy = cy + math.sin(sa) * 4
            pygame.draw.circle(surf, (*c["stamen"], 230), (int(sx), int(sy)), 3)
        pygame.draw.circle(surf, (*c["stamen"], 255), (cx, cy), 5)
        pygame.draw.circle(surf, (*c["spark"], 200), (cx - 1, cy - 1), 2)

        # Tiny floating sparkles around the bloom
        sparkle_pts = [
            (cx - 22, cy - 18), (cx + 24, cy - 12), (cx + 20, cy + 22),
            (cx - 18, cy + 20), (cx + 8, cy - 28),
        ]
        for i, (sx, sy) in enumerate(sparkle_pts):
            if (variant + i) % 2 == 0:
                pygame.draw.circle(surf, (*c["spark"], 140), (int(sx), int(sy)), 1)
        return surf

    def hazard_xs(self):
        return [obj["rect"].centerx for obj in self.objects]

    def spawn(self, peer_xs=None, score=0):
        peer_xs = peer_xs or []
        frame_idx = random.randint(0, len(self.frames) - 1)
        rect = self.frames[frame_idx].get_rect()
        gap = hazard_gap_for(score)
        tier = dodge_tier(score)

        near = max(50, 120 - tier * 10)
        far = max(near + 90, 520 - tier * 40)
        for _ in range(8):
            x = self.screen_width + random.randint(int(near), int(far))
            if _spawn_x_clear(x, peer_xs, min_gap=gap):
                break
        else:
            x = self.screen_width + gap + random.randint(160, 420)

        rect.x = x
        ground_line = self.screen_height - GROUND_HEIGHT
        min_y = ground_line - 250 - min(40, tier * 6)
        max_y = ground_line - 130 + min(20, tier * 4)
        base_y = random.randint(int(min_y), int(max_y))
        rect.y = base_y
        self.objects.append({
            "rect": rect,
            "base_y": base_y,
            "phase": random.uniform(0, math.tau),
            "amplitude": random.uniform(12, 24 + tier * 2),
            "bob_speed": random.uniform(0.04, 0.075 + tier * 0.008),
            "frame_idx": frame_idx,
            "spin": random.choice([-1, 1]) * random.uniform(0.6, 1.4),
            "angle": random.uniform(0, 360),
            "drift": random.uniform(-0.35, 0.35),
            "scale": random.uniform(0.9, 1.12),
            "content": self.contents[frame_idx],
        })
        return rect.centerx

    def update(self, score, peer_xs=None):
        peer_xs = list(peer_xs or [])
        self.spawn_timer += 1
        gap = hazard_gap_for(score)
        current_speed = hazard_speed_for(self.speed, score)
        tier = dodge_tier(score)

        if self.spawn_timer >= self.next_interval:
            tentative = self.screen_width + max(100, 200 - tier * 14)
            if _spawn_x_clear(tentative, peer_xs + self.hazard_xs(), min_gap=gap):
                new_x = self.spawn(peer_xs + self.hazard_xs(), score=score)
                peer_xs.append(new_x)
                self.spawn_timer = 0
                lo = max(36, 85 - tier * 9)
                hi = max(lo + 18, 145 - tier * 12)
                self.next_interval = random.randint(int(lo), int(hi))
            else:
                self.spawn_timer = max(0, self.spawn_timer - max(10, 22 - tier))

        for obj in self.objects:
            obj["phase"] += obj["bob_speed"]
            wobble = math.sin(obj["phase"] * 2.1) * 0.5
            obj["angle"] = (obj["angle"] + obj["spin"] + wobble) % 360
            obj["rect"].x -= current_speed
            sway = math.sin(obj["phase"]) * obj["amplitude"]
            flutter = math.sin(obj["phase"] * 1.6) * 5
            obj["rect"].y = int(obj["base_y"] + sway + flutter)
            obj["rect"].x += obj["drift"] + math.cos(obj["phase"] * 0.85) * 0.35

        self.objects = [o for o in self.objects if o["rect"].right > 0]

    def draw(self, surface):
        for obj in self.objects:
            frame = self.frames[obj["frame_idx"]]
            pulse = 1.0 + 0.03 * math.sin(obj["phase"] * 1.8)
            scale = obj["scale"] * pulse

            # Soft bloom under the blossom
            glow = pygame.transform.rotozoom(frame, obj["angle"], scale * 1.18)
            glow.set_alpha(45)
            gr = glow.get_rect(center=obj["rect"].center)
            surface.blit(glow, gr.topleft)

            rotated = pygame.transform.rotozoom(frame, obj["angle"], scale)
            r = rotated.get_rect(center=obj["rect"].center)
            surface.blit(rotated, r.topleft)

    def check_collision(self, player_hitbox):
        for obj in self.objects:
            hit = make_hitbox(obj["rect"], obj["content"], shrink_x=0.22, shrink_y=0.18)
            if player_hitbox.colliderect(hit):
                return True
        return False


class Background:
    def __init__(self, screen_width, screen_height, image_path, ground_height=GROUND_HEIGHT):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.ground_height = ground_height
        # Sky / scene area sits above the walk surface
        self.sky_height = screen_height - ground_height

        raw_image = pygame.image.load(image_path).convert()
        img_width, img_height = raw_image.get_size()
        scale = self.sky_height / float(img_height)
        new_width = int(img_width * scale)

        self.image = pygame.transform.scale(raw_image, (new_width, self.sky_height))
        self.img_width = new_width

        self.x = 0
        self.speed = 2.4
        self._build_ground()

    def _build_ground(self):
        """Layered ground strip the character walks on."""
        gh = self.ground_height
        self.ground = pygame.Surface((self.screen_width, gh))
        # Dirt base
        self.ground.fill((62, 44, 34))
        # Top grass lip
        pygame.draw.rect(self.ground, (78, 128, 58), (0, 0, self.screen_width, 18))
        pygame.draw.rect(self.ground, (98, 150, 72), (0, 0, self.screen_width, 6))
        # Soil bands + pebbles
        pygame.draw.rect(self.ground, (74, 52, 40), (0, 22, self.screen_width, 10))
        for i in range(0, self.screen_width, 48):
            pygame.draw.ellipse(self.ground, (88, 66, 50), (i + 8, 40, 18, 8))
            pygame.draw.ellipse(self.ground, (50, 36, 28), (i + 28, 58, 12, 7))
        # Darker shadow under the grass edge
        pygame.draw.line(self.ground, (40, 28, 22), (0, 18), (self.screen_width, 18), 2)

    def update(self, score):
        current_speed = self.speed + speed_tier(score) * 0.45
        self.x -= current_speed

        while self.x < -self.img_width:
            self.x += self.img_width

    def draw(self, surface):
        pos_x = self.x % self.img_width
        x_pos = pos_x - self.img_width
        while x_pos < self.screen_width:
            surface.blit(self.image, (x_pos, 0))
            x_pos += self.img_width
        surface.blit(self.ground, (0, self.sky_height))

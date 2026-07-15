import pygame
import cv2
import sys
import numpy as np
from vision import VisionTracker
from entities import Player, ObstacleManager, FlyingObjectManager, Background, Button


class Game:
    MENU = 0
    PLAYING = 1
    GAME_OVER = 2

    def __init__(self):
        pygame.init()
        self.sw, self.sh = 1280, 720
        self.screen = pygame.display.set_mode((self.sw, self.sh))
        pygame.display.set_caption("YumRun")
        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("impact", 36)
        self.sub_font = pygame.font.SysFont("segoeui", 22)
        self.large_font = pygame.font.SysFont("impact", 72)
        self.title_font = pygame.font.SysFont("impact", 110)

        try:
            self.tracker = VisionTracker()
        except Exception:
            print("Camera initialization failed. Ensure webcam is connected.")
            self.tracker = None

        self.state = self.MENU
        self.player = None
        self.obstacles = None
        self.flying = None
        self.background = None
        self.score = 0
        self.menu_time = 0

        # Scenic backdrop for the transparent menu
        self.menu_bg = Background(self.sw, self.sh, "assets/background.png")

        self.setup_menu()

    def setup_menu(self):
        bw, bh = 260, 64
        cx = self.sw // 2 - bw // 2
        self.play_button = Button(
            cx, self.sh // 2 - 10, bw, bh, "PLAY",
            color=(255, 183, 178, 70),
            hover_color=(255, 183, 178, 140),
            border_color=(255, 200, 190, 220),
        )
        self.quit_button = Button(
            cx, self.sh // 2 + 70, bw, bh, "QUIT",
            color=(255, 255, 255, 40),
            hover_color=(255, 255, 255, 100),
            border_color=(255, 255, 255, 160),
        )

    def start_new_game(self):
        self.player = Player(self.sw, self.sh, 0)
        self.obstacles = ObstacleManager(self.sw, self.sh, "assets/obstacle.png")
        self.flying = FlyingObjectManager(self.sw, self.sh)
        self.background = Background(self.sw, self.sh, "assets/background.png")
        self.score = 0
        self.state = self.PLAYING

    def handle_menu(self, mouse_pos, mouse_clicked):
        self.play_button.update(mouse_pos)
        self.quit_button.update(mouse_pos)

        if self.play_button.is_clicked(mouse_pos, mouse_clicked):
            self.start_new_game()

        if self.quit_button.is_clicked(mouse_pos, mouse_clicked):
            self.quit_game()

    def handle_playing(self):
        frame = None

        if self.tracker and self.tracker.is_running():
            jump_triggered, _run_triggered, frame = self.tracker.process_frame()
            if jump_triggered:
                self.player.jump()

        self.player.is_running = True

        self.score += 0.1
        self.background.update(self.score)
        self.player.update()
        # Stagger ground vs flying so they don't arrive in the same column
        self.obstacles.update(self.score, peer_xs=self.flying.hazard_xs())
        self.flying.update(self.score, peer_xs=self.obstacles.hazard_xs())

        player_hitbox = self.player.get_hitbox()
        if self.obstacles.check_collision(player_hitbox) or self.flying.check_collision(player_hitbox):
            self.state = self.GAME_OVER

        return frame

    def handle_game_over(self, events):
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    self.start_new_game()
                if event.key == pygame.K_m:
                    self.state = self.MENU

    def draw_menu(self):
        # Live scrolling scene — no solid menu fill (transparent UI over game art)
        self.menu_bg.update(self.menu_time * 0.35)
        self.menu_bg.draw(self.screen)
        self.menu_time += 1

        # Soft tint only — scenery stays visible (transparent menu background)
        overlay = pygame.Surface((self.sw, self.sh), pygame.SRCALPHA)
        overlay.fill((12, 16, 28, 55))
        self.screen.blit(overlay, (0, 0))

        # Glass card (mostly transparent)
        card_w, card_h = 480, 360
        card = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        pygame.draw.rect(card, (255, 255, 255, 28), card.get_rect(), border_radius=28)
        pygame.draw.rect(card, (255, 255, 255, 70), card.get_rect(), width=2, border_radius=28)
        self.screen.blit(card, (self.sw // 2 - card_w // 2, self.sh // 2 - card_h // 2 - 20))

        title = self.title_font.render("YumRun", True, (255, 232, 228))
        # Soft shadow
        shadow = self.title_font.render("YumRun", True, (20, 20, 30))
        title_rect = title.get_rect(center=(self.sw // 2, self.sh // 2 - 130))
        self.screen.blit(shadow, title_rect.move(3, 4))
        self.screen.blit(title, title_rect)

        subtitle = self.sub_font.render("Jump with your body  ·  dodge everything", True, (235, 235, 245))
        sub_rect = subtitle.get_rect(center=(self.sw // 2, self.sh // 2 - 62))
        self.screen.blit(subtitle, sub_rect)

        self.play_button.draw(self.screen)
        self.quit_button.draw(self.screen)

        hint = self.sub_font.render("SPACE to jump in-game", True, (210, 210, 220))
        hint_rect = hint.get_rect(center=(self.sw // 2, self.sh - 48))
        self.screen.blit(hint, hint_rect)

    def draw_playing(self, frame):
        self.background.draw(self.screen)
        self.obstacles.draw(self.screen)
        self.flying.draw(self.screen)
        self.player.draw(self.screen)

        score_text = self.font.render(f"SCORE: {int(self.score)}", True, (255, 255, 255))
        self.screen.blit(score_text, (self.sw - 200, 20))

        if frame is not None:
            pip_w, pip_h = 240, 180
            frame_resized = cv2.resize(frame, (pip_w, pip_h))
            frame_surface = pygame.surfarray.make_surface(np.swapaxes(frame_resized, 0, 1))

            border_rect = pygame.Rect(15, 15, pip_w + 10, pip_h + 10)
            pygame.draw.rect(self.screen, (255, 183, 178), border_rect, border_radius=10)
            self.screen.blit(frame_surface, (20, 20))

    def draw_game_over(self):
        veil = pygame.Surface((self.sw, self.sh), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 120))
        self.screen.blit(veil, (0, 0))

        go_text = self.large_font.render("GAME OVER", True, (255, 100, 100))
        self.screen.blit(go_text, (self.sw // 2 - go_text.get_width() // 2, self.sh // 2 - 100))

        score_text = self.font.render(f"FINAL SCORE: {int(self.score)}", True, (255, 255, 255))
        self.screen.blit(score_text, (self.sw // 2 - score_text.get_width() // 2, self.sh // 2))

        restart_text = self.font.render("Press SPACE to restart or M for menu", True, (255, 255, 255))
        self.screen.blit(restart_text, (self.sw // 2 - restart_text.get_width() // 2, self.sh // 2 + 80))

    def quit_game(self):
        if self.tracker:
            self.tracker.cleanup()
        pygame.quit()
        sys.exit()

    def run(self):
        while True:
            mouse_clicked = False
            mouse_pos = pygame.mouse.get_pos()
            events = pygame.event.get()

            for event in events:
                if event.type == pygame.QUIT:
                    self.quit_game()
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        self.quit_game()
                    if event.key == pygame.K_SPACE and self.state == self.PLAYING:
                        self.player.jump()
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mouse_clicked = True

            if self.state == self.MENU:
                self.handle_menu(mouse_pos, mouse_clicked)
                self.draw_menu()
            elif self.state == self.PLAYING:
                frame = self.handle_playing()
                self.draw_playing(frame)
            elif self.state == self.GAME_OVER:
                self.handle_game_over(events)
                # Keep last playfield visible under transparent veil
                if self.background:
                    self.background.draw(self.screen)
                    self.obstacles.draw(self.screen)
                    self.flying.draw(self.screen)
                    self.player.draw(self.screen)
                self.draw_game_over()

            pygame.display.flip()
            self.clock.tick(60)


if __name__ == "__main__":
    game = Game()
    game.run()

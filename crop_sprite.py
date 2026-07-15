import cv2
import numpy as np
import sys

def crop_sprites(img_path, output_prefix, num_frames=4):
    img = cv2.imread(img_path, cv2.IMREAD_UNCHANGED)
    if img is None:
        print("Failed to load image")
        return
        
    if img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)

    h, w = img.shape[:2]
    
    # Remove white background
    # The generated image has a solid white/off-white background
    # Let's target light colors near white
    lower_white = np.array([240, 240, 240, 255])
    upper_white = np.array([255, 255, 255, 255])
    mask = cv2.inRange(img, lower_white, upper_white)
    img[mask > 0] = [0, 0, 0, 0]

    # Another pass for the top-left corner color just in case
    bg_color = img[0, 0, :3]
    lower = np.clip(bg_color - 15, 0, 255)
    lower = np.append(lower, 255)
    upper = np.clip(bg_color + 15, 0, 255)
    upper = np.append(upper, 255)
    mask2 = cv2.inRange(img, lower, upper)
    img[mask2 > 0] = [0, 0, 0, 0]

    frame_width = w // num_frames
    
    for i in range(num_frames):
        start_x = i * frame_width
        end_x = (i + 1) * frame_width
        frame = img[:, start_x:end_x]
        
        cv2.imwrite(f"{output_prefix}_{i}.png", frame)
    print(f"Successfully exported {num_frames} frames.")

crop_sprites('/home/yumi/.gemini/antigravity/brain/0eddbef6-966c-42a9-a1c7-7ed1dbd925ba/sprite_sheet_1776262010051.png', '/home/yumi/Documents/game/assets/run')

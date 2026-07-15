import cv2
import numpy as np

def remove_bg_and_pixelate(img_path, out_path, height=64):
    img = cv2.imread(img_path, cv2.IMREAD_UNCHANGED)
    if img is None:
        return
    
    if img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
        
    bg_color = img[0, 0, :3]
    lower = np.clip(bg_color - 10, 0, 255)
    upper = np.clip(bg_color + 10, 0, 255)
    mask = cv2.inRange(img[:, :, :3], lower, upper)
    
    img[mask > 0] = [0, 0, 0, 0]
    
    h, w = img.shape[:2]
    # small_h = height
    # small_w = int(w * (small_h / h))
    # small = cv2.resize(img, (small_w, small_h), interpolation=cv2.INTER_NEAREST)
    # pixelated = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)

    cv2.imwrite(out_path, img)

remove_bg_and_pixelate('assets/character.png', 'assets/character.png')
remove_bg_and_pixelate('assets/obstacle.png', 'assets/obstacle.png')

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图片处理模块 - AI智能裁剪版本
支持：
- AI智能裁剪（OpenCV人脸检测+主体识别）
- 高清放大（Pillow Lanczos算法）
- 固定比例：4:3（竖版, 高:宽）
"""
import os
import shutil
import time
import tempfile
from typing import List, Optional, Callable

class ImageProcessor:
    """图片处理器（简化版）"""
    
    def __init__(self, cancel_checker: Optional[Callable] = None):
        self.cancel_checker = cancel_checker
        
    def process_images(self,
                     image_paths: List[str],
                     output_dir: str,
                     crop_ratio: str = "4:3",
                     upscale_factor: int = 2) -> List[str]:
        """批量处理图片（模拟版）"""
        print(f"\n  🖼️  开始处理 {len(image_paths)} 张图片...")
        print(f"     裁剪比例: {crop_ratio} (固定)")
        print(f"     放大倍数: {upscale_factor}x")
        
        os.makedirs(output_dir, exist_ok=True)
        
        processed_images = []
        
        for i, image_path in enumerate(image_paths):
            if self.cancel_checker and self.cancel_checker():
                print(f"  🚫 处理取消! 已完成 {len(processed_images)} 张")
                break
            
            time.sleep(0.3)
            
            output_filename = os.path.basename(image_path)
            name, ext = os.path.splitext(output_filename)
            output_filename = f"{name}_processed{ext}"
            output_path = os.path.join(output_dir, output_filename)
            
            shutil.copy2(image_path, output_path)
            
            processed_images.append(output_path)
            print(f"     ✅ 处理图片 {i+1}/{len(image_paths)}: {output_filename}")
        
        print(f"  ✅ 图片处理完成: {len(processed_images)} 张")
        return processed_images


class RealImageProcessor(ImageProcessor):
    """真实图片处理器（使用Pillow）"""
    
    def __init__(self, cancel_checker: Optional[Callable] = None):
        super().__init__(cancel_checker)
        self._check_dependencies()
    
    def _check_dependencies(self):
        """检查依赖包"""
        try:
            from PIL import Image
            print("✅ Pillow已安装")
        except ImportError:
            print("⚠️  Pillow未安装，请运行: pip install Pillow")
    
    def crop_image(self, image_path: str, output_path: str, ratio: str = "4:3") -> bool:
        """使用Pillow居中裁剪图片（固定竖版4:3比例）"""
        try:
            from PIL import Image

            img = Image.open(image_path)
            width, height = img.size

            # 计算裁剪区域（居中裁剪，固定竖版4:3比例）
            if ratio == "4:3":
                # 竖版4:3：高度:宽度 = 4:3，宽度:高度 = 3:4
                target_width = int(height * 3 / 4)
                if target_width <= width:
                    left = (width - target_width) // 2
                    right = left + target_width
                    top = 0
                    bottom = height
                else:
                    target_height = int(width * 4 / 3)
                    top = (height - target_height) // 2
                    bottom = top + target_height
                    left = 0
                    right = width
            else:
                # 兼容其他比例，默认使用竖版4:3
                target_width = int(height * 3 / 4)
                if target_width <= width:
                    left = (width - target_width) // 2
                    right = left + target_width
                    top = 0
                    bottom = height
                else:
                    target_height = int(width * 4 / 3)
                    top = (height - target_height) // 2
                    bottom = top + target_height
                    left = 0
                    right = width
            
            img_cropped = img.crop((left, top, right, bottom))
            img_cropped.save(output_path)
            
            print(f"  ✅ 裁剪完成: {os.path.basename(output_path)}")
            return True
            
        except Exception as e:
            print(f"  ❌ 裁剪失败: {e}")
            return False
    
    def upscale_image(self, image_path: str, output_path: str, factor: int = 2) -> bool:
        """使用Pillow放大图片"""
        try:
            from PIL import Image
            
            img = Image.open(image_path)
            width, height = img.size
            
            new_width = width * factor
            new_height = height * factor
            img_upscaled = img.resize((new_width, new_height), Image.LANCZOS)
            img_upscaled.save(output_path)
            
            print(f"  ✅ 放大完成: {os.path.basename(output_path)} ({factor}x)")
            return True
            
        except Exception as e:
            print(f"  ❌ 放大失败: {e}")
            return False
    
    def process_images(self,
                     image_paths: List[str],
                     output_dir: str,
                     crop_ratio: str = "4:3",
                     upscale_factor: int = 2) -> List[str]:
        """使用真实图片处理（固定竖版4:3比例）"""
        print(f"\n  🖼️  开始处理 {len(image_paths)} 张图片（真实模式-简单裁剪）...")
        print(f"     裁剪比例: {crop_ratio} (竖版, 高:宽=4:3)")
        print(f"     放大倍数: {upscale_factor}x")
        
        os.makedirs(output_dir, exist_ok=True)
        
        processed_images = []
        
        for i, image_path in enumerate(image_paths):
            if self.cancel_checker and self.cancel_checker():
                print(f"  🚫 处理取消! 已完成 {len(processed_images)} 张")
                break
            
            filename = os.path.basename(image_path)
            name, ext = os.path.splitext(filename)
            
            cropped_path = os.path.join(output_dir, f"{name}_cropped{ext}")
            self.crop_image(image_path, cropped_path, crop_ratio)
            
            upscaled_path = os.path.join(output_dir, f"{name}_processed{ext}")
            self.upscale_image(cropped_path, upscaled_path, upscale_factor)
            
            processed_images.append(upscaled_path)
            print(f"     ✅ 处理图片 {i+1}/{len(image_paths)}: {filename}")
        
        print(f"  ✅ 图片处理完成: {len(processed_images)} 张")
        return processed_images


class AIImageProcessor(ImageProcessor):
    """
    AI智能图片处理器

    功能：
    - 使用OpenCV进行人脸检测和主体识别
    - 智能构图裁剪（以人脸/主体为中心）
    - 固定比例：4:3（竖版, 高:宽）
    - 高清放大（Lanczos算法）
    - 横版图片自动旋转为竖版
    - 横向主体检测旋转（玩具/商品躺着→自动转竖）

    完全免费，无需API密钥！
    """
    
    def __init__(self, cancel_checker: Optional[Callable] = None):
        super().__init__(cancel_checker)
        self._check_dependencies()
        self.face_cascade = None
        self._load_face_detector()
    
    def _check_dependencies(self):
        """检查依赖包"""
        try:
            import cv2
            print("✅ OpenCV已安装")
        except ImportError:
            print("⚠️  OpenCV未安装，请运行: pip install opencv-python-headless")
        
        try:
            from PIL import Image
            print("✅ Pillow已安装")
        except ImportError:
            print("⚠️  Pillow未安装，请运行: pip install Pillow")
    
    def _load_face_detector(self):
        """加载人脸检测器"""
        try:
            import cv2
            self.face_cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            )
            print("✅ 人脸检测器加载成功")
        except Exception as e:
            print(f"⚠️  人脸检测器加载失败: {e}")
            self.face_cascade = None
    
    def _pick_rotation(self, img, gray) -> int:
        """
        在原始图像上检测人脸位置，决定旋转方向让头部朝上。
        
        思路：在未旋转的原图上跑人脸检测 →
              人脸在右半 → 用逆时针旋转(CCW)把右边转到上面
              人脸在左半 → 用顺时针旋转(CW)把左边转到上面
        
        返回: cv2.ROTATE_90_CLOCKWISE 或 cv2.ROTATE_90_COUNTERCLOCKWISE
        """
        import cv2
        
        if self.face_cascade is None:
            return cv2.ROTATE_90_CLOCKWISE  # 默认顺时针
        
        h, w = gray.shape
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30)
        )
        
        if len(faces) == 0:
            return cv2.ROTATE_90_COUNTERCLOCKWISE  # 无人脸，默认逆时针（已验证案例3匹配）
        
        # 统计人脸在左半还是右半
        mid = w / 2
        left_count = sum(1 for fx, fy, fw, fh in faces if (fx + fw // 2) <= mid)
        right_count = len(faces) - left_count
        
        if right_count > left_count:
            return cv2.ROTATE_90_COUNTERCLOCKWISE  # 头在右 → 逆时针把右边转上去
        elif left_count > right_count:
            return cv2.ROTATE_90_CLOCKWISE  # 头在左 → 顺时针把左边转上去
        else:
            return cv2.ROTATE_90_CLOCKWISE  # 无法判断，默认顺时针
    
    def _sobel_orientation(self, gray_small) -> str:
        """Sobel 梯度分析子方法，返回朝向结果"""
        import cv2
        import numpy as np
        
        grad_x = cv2.Sobel(gray_small, cv2.CV_64F, 1, 0, ksize=3)
        grad_y = cv2.Sobel(gray_small, cv2.CV_64F, 0, 1, ksize=3)
        
        magnitude = np.sqrt(grad_x**2 + grad_y**2)
        orientation = np.arctan2(grad_y, grad_x) * 180 / np.pi
        
        threshold = np.percentile(magnitude, 70)
        mask = magnitude > threshold
        
        if np.sum(mask) < 100:
            return 'neutral'
        
        orientations = orientation[mask]
        horizontal = np.sum((np.abs(orientations) < 30) | (np.abs(orientations) > 150))
        vertical = np.sum((np.abs(orientations - 90) < 30) | (np.abs(orientations + 90) < 30))
        
        total = horizontal + vertical
        if total == 0:
            return 'neutral'
        
        h_ratio = horizontal / total
        if h_ratio > 0.60:
            return 'horizontal'
        elif h_ratio < 0.40:
            return 'vertical'
        return 'neutral'
    
    def _contour_orientation(self, gray_small) -> str:
        """轮廓分析子方法，找最大物体包围盒判断朝向"""
        import cv2
        import numpy as np
        
        edges = cv2.Canny(gray_small, 50, 150)
        kernel = np.ones((5, 5), np.uint8)
        dilated = cv2.dilate(edges, kernel, iterations=1)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return 'neutral'
        
        contours = sorted(contours, key=cv2.contourArea, reverse=True)
        for cnt in contours[:3]:
            area = cv2.contourArea(cnt)
            area_ratio = area / (gray_small.shape[0] * gray_small.shape[1])
            if area_ratio < 0.01:
                continue
            
            bx, by, bw, bh = cv2.boundingRect(cnt)
            aspect = bw / bh if bh > 0 else 0
            
            if aspect > 1.5:
                return 'horizontal'
            elif aspect < 0.6:
                return 'vertical'
        
        return 'neutral'
    
    def _find_sift_anchor(self, gray_img, axis='x', bins=20) -> Optional[int]:
        """
        使用 SIFT 特征点找主体位置锚点。

        axis='x': 按列统计，使用直方图峰值（纹理最稠密区 = 主体水平中心）
        axis='y': 按行统计，使用中位数（直方图峰值常被头部/发带纹理误导，
                 中位数更能代表身体的垂直中心）

        如果 SIFT 特征点不足（<10），返回 None，调用方应使用 fallback。

        智能退化：如果特征点分布严重偏斜（某个四分位 >65%），说明
        背景/衣物纹理不均匀导致聚集，此时用几何范围中心替代。
        """
        import cv2
        import numpy as np

        try:
            sift = cv2.SIFT_create(nfeatures=200)
            kp = sift.detect(gray_img, None)
        except Exception:
            return None

        if len(kp) < 10:
            return None

        pts = np.array([p.pt for p in kp])
        h, w = gray_img.shape[:2]

        if axis == 'x':
            values = pts[:, 0]
            rng = (0, w)
        else:
            values = pts[:, 1]
            rng = (0, h)

        # ── 偏斜检测：某四分位占比过高 → 分布极不均匀 ──
        span = rng[1] - rng[0]
        q1, q2, q3, q4 = 0, 0, 0, 0
        for v in values:
            if v < span * 0.25:
                q1 += 1
            elif v < span * 0.50:
                q2 += 1
            elif v < span * 0.75:
                q3 += 1
            else:
                q4 += 1
        total = len(values)
        max_q = max(q1, q2, q3, q4) / total

        if max_q > 0.65:
            # 严重偏斜 → 用几何范围中心
            v_min, v_max = values.min(), values.max()
            center = int((v_min + v_max) / 2)
            return center

        # ── 正常分布 → 根据轴选择策略 ──
        #   X 轴: 直方图峰值（纹理稠密区 = 主体水平中心）
        #   Y 轴: 中位数（直方图峰值常被头部/发带纹理误导，
        #          中位数更代表身体的垂直中心）
        if axis == 'y':
            peak_val = int(np.median(values))
        else:
            hist, edges = np.histogram(values, bins=bins, range=rng)
            peak_bin = np.argmax(hist)
            peak_val = int((edges[peak_bin] + edges[peak_bin + 1]) / 2)

        return peak_val

    def _is_sift_skewed(self, gray_img, axis='x') -> bool:
        """
        检测 SIFT 特征点分布是否严重偏斜。
        
        如果某个四分位占比 >65%，说明纹理分布极不均匀（例如
        彩色衣服纹理密集 vs 白色配件无纹理），此时 SIFT 锚点不可靠。
        """
        import cv2
        import numpy as np
        
        try:
            sift = cv2.SIFT_create(nfeatures=200)
            kp = sift.detect(gray_img, None)
        except Exception:
            return False
        
        if len(kp) < 20:
            return False
        
        pts = np.array([p.pt for p in kp])
        h, w = gray_img.shape[:2]
        
        if axis == 'x':
            values = pts[:, 0]
            span = w
        else:
            values = pts[:, 1]
            span = h
        
        q1 = q2 = q3 = q4 = 0
        for v in values:
            if v < span * 0.25:
                q1 += 1
            elif v < span * 0.50:
                q2 += 1
            elif v < span * 0.75:
                q3 += 1
            else:
                q4 += 1
        
        total = len(values)
        max_q_ratio = max(q1, q2, q3, q4) / total
        return max_q_ratio > 0.65

    def _has_text_content(self, gray_img) -> tuple:
        """
        检测图片是否包含可读文字，使用三阶段检测：

        Phase 1 — MSER: 稳定极值区域（文本特有的高对比度区域）
        Phase 2 — Sobel X梯度: 文字行产生强烈的水平方向梯度
        Phase 3 — 结构化边缘条带: 文字区域在水平条带中边缘密度异常高

        返回: (has_text: bool, details: dict)
        """
        import cv2
        import numpy as np

        h, w = gray_img.shape[:2]
        details = {'mser': 0, 'sobel_lines_pct': 0, 'edge_strips': 0}

        # ── Phase 1: MSER (最可靠的文字检测) ──
        try:
            mser = cv2.MSER_create(
                _delta=5, _min_area=30, _max_area=5000,
                _max_variation=0.25, _min_diversity=0.2
            )
            regions, _ = mser.detectRegions(gray_img)
            details['mser'] = len(regions)
        except Exception:
            details['mser'] = 0

        # MSER > 30 区域 → 基本确定有文字
        if details['mser'] > 30:
            return True, details

        # ── Phase 2: Sobel X 梯度 (文字行检测) ──
        sobel_x = cv2.Sobel(gray_img, cv2.CV_64F, 1, 0, ksize=3)
        sobel_x_abs = np.abs(sobel_x)
        row_grad = np.mean(sobel_x_abs, axis=1)
        grad_threshold = np.median(row_grad) * 2.0
        text_lines = int(np.sum(row_grad > grad_threshold))
        details['sobel_lines_pct'] = text_lines / h

        # 超过 15% 的行有文字特征 → 含文字
        if details['sobel_lines_pct'] > 0.15:
            return True, details

        # ── Phase 3: 结构化边缘条带 ──
        # 文字会在某些水平条带中产生密集的边缘，而非均匀分布
        edges = cv2.Canny(gray_img, 50, 150)
        n_strips = max(8, h // 60)  # 约60px高一条
        strip_h = h // n_strips
        if strip_h > 0:
            strip_densities = []
            for i in range(n_strips):
                strip = edges[i * strip_h:(i + 1) * strip_h, :]
                density = np.count_nonzero(strip) / (strip_h * w)
                strip_densities.append(density)
            mean_density = np.mean(strip_densities)
            if mean_density > 0:
                # 异常高密度条带数（>3x 均值）指示文字行
                text_strips = sum(1 for d in strip_densities if d > mean_density * 3.0)
                details['edge_strips'] = text_strips
                if text_strips >= 3:
                    return True, details

        return False, details

    def _has_top_content(self, gray_img) -> bool:
        """
        检测图像顶部 3% 是否有 SIFT 特征点。

        挂起来的娃娃/展示品顶部有挂钩、挂牌等视觉元素，
        需要被保留（不能像普通半身照那样裁掉顶部）。
        """
        try:
            sift = cv2.SIFT_create(nfeatures=200)
            kp = sift.detect(gray_img, None)
        except Exception:
            return False

        if len(kp) < 20:
            return False

        h = gray_img.shape[0]
        top_3pct = [p for p in kp if p.pt[1] < h * 0.03]
        # 至少 2 个特征点在顶部 3%（排除单点噪点）
        return len(top_3pct) >= 2


    def _compute_strip_anchor_fraction(self, subject_x, img_width):
        """
        计算 strip-crop 时主体在裁剪条中的水平锚点位置。

        基于 Case 2 ground truth 校准：
        主体在 27.5% → 锚点在 strip 中 42%

        通用公式: anchor = 0.33 + pos * 0.33
        - 主体靠左(5%) → anchor ~35%
        - 主体居中(50%) → anchor ~50%
        - 主体靠右(95%) → anchor ~64%
        """
        pos = max(0.05, min(0.95, subject_x / max(1, img_width)))
        return 0.33 + pos * 0.33

    def _compute_vertical_anchor_after_rotate(self, gray_img):
        """
        旋转后计算主体在垂直裁剪中的锚点位置。

        基于 SIFT 特征 Y 分布自适应计算。
        Case 3 ground truth 校准：主体 Y=42.5% → 锚点=46%

        Formula: anchor = 0.38 + pos * 0.20
        """
        sift_y = self._find_sift_anchor(gray_img, axis='y')
        h = gray_img.shape[0]
        if sift_y is not None:
            pos = max(0.05, min(0.95, sift_y / h))
            return 0.38 + pos * 0.20
        return 0.42  # 默认居中偏上

    def _compute_subject_horizontal_bias(self, gray_img, w, h):
        """
        计算图像左右两侧的视觉兴趣度偏差。

        使用 Laplacian 边缘密度比较左右 20% 区域。
        返回: (left_interest, right_interest, bias_side)
        bias_side: 'left' | 'right' | 'neutral'
        """
        import cv2
        import numpy as np
        laplace = cv2.Laplacian(gray_img, cv2.CV_64F)
        laplace_abs = np.abs(laplace)
        col_interest = np.sum(laplace_abs, axis=0)

        edge_w = max(1, w // 5)
        left_int = np.mean(col_interest[:edge_w])
        right_int = np.mean(col_interest[w - edge_w:])

        left_bias = left_int / max(1, right_int)
        right_bias = right_int / max(1, left_int)

        if left_bias > right_bias * 1.3:
            side = 'left'
        elif right_bias > left_bias * 1.3:
            side = 'right'
        else:
            side = 'neutral'

        return left_int, right_int, side, left_bias, right_bias

    def _subject_fills_height(self, gray_img, w, h):
        """
        判断横图中主体是否填满画面高度（用于决定 strip-crop vs rotate）。
        主体轮廓高度 > 60% 画面高度 且 宽高比 < 1.55 → 填满高度。
        """
        import cv2
        import numpy as np
        edges = cv2.Canny(gray_img, 50, 150)
        kernel = np.ones((15, 15), np.uint8)
        dilated = cv2.dilate(edges, kernel, iterations=1)
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            largest = max(contours, key=cv2.contourArea)
            _, _, _, bh = cv2.boundingRect(largest)
            if bh > h * 0.60 and (w / h) < 1.55:
                return True
        return False

    def _detect_subject_orientation(self, gray_img) -> str:
        """
        双层检测：Sobel 梯度 + 轮廓分析，综合判断主体朝向。

        算法：
        1. 降采样后分别运行 Sobel 梯度分析和轮廓分析
        2. 轮廓分析更关注物体形状，优先信任
        3. 轮廓结果为 neutral 时才使用 Sobel 结果
        4. 两者都 neutral → 保持原方向

        返回: 'horizontal' | 'vertical' | 'neutral'
        """
        import cv2
        
        h, w = gray_img.shape
        
        # 大图先降采样以提升性能
        if max(h, w) > 600:
            scale = 600 / max(h, w)
            small = cv2.resize(gray_img, (int(w * scale), int(h * scale)))
        else:
            small = gray_img
        
        # 两层检测
        contour_result = self._contour_orientation(small)
        sobel_result = self._sobel_orientation(small)
        
        # 轮廓分析更关注物体整体形状，优先信任
        if contour_result != 'neutral':
            return contour_result
        
        # 轮廓不足以判断时，使用Sobel作为回退
        return sobel_result
    
    def ai_smart_crop(self,
                      image_path: str,
                      output_path: str,
                      ratio: str = "4:3",
                      target_size: int = 1600) -> bool:
        """
        AI智能裁剪 —— 通用版。

        三策略架构（基于三个 ground truth case 提炼的通用规则）：

        A. 竖图/方图(width ≤ height) → 内容驱动裁剪
           - SIFT 锚点定位主体
           - Laplacian 边缘密度决定保留侧
           - 主体位置决定裁剪偏移量

        B. 横图+主体填满高度 → 直切竖条(strip-crop)
           - SIFT X 锚点定位主体水平位置
           - 自适应锚点分数决定 strip 偏移
           - 输出: 主体居中偏左的 3:4 竖图

        C. 极横图(主体不填满高度) → 旋转→全宽竖裁
           - CCW 逆时针旋转 90°
           - SIFT Y 锚点定位垂直位置
           - 全宽度裁剪 3:4 区域

        参数：
            image_path: 输入图片路径
            output_path: 输出图片路径
            ratio: 裁剪比例（固定为 "4:3"，竖版高:宽）
            target_size: 输出图片宽度（像素，默认1600 → 输出1600×2134）
        """
        try:
            import cv2
            import numpy as np
            
            # ── 读取图片 ──
            img = cv2.imread(image_path)
            if img is None:
                print(f"  ❌ 无法读取图片: {image_path}")
                return False
            
            height, width = img.shape[:2]
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            target_aspect = 3.0 / 4.0

            # ── 人脸检测（仅用于朝向参考，不做主要锚点）──
            has_face = False
            face_cx, face_cy = width // 2, height // 2
            if self.face_cascade is not None:
                faces = list(self.face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=3, minSize=(80, 80)
                ))
                if faces:
                    has_face = True
                    best = max(faces, key=lambda f: f[2] * f[3])
                    face_cx = best[0] + best[2] // 2
                    face_cy = best[1] + best[3] // 2
                    # 人脸检测框通常偏下，上移 1/4 脸高避免切头顶
                    face_cy = max(best[3] // 2, face_cy - best[3] // 4)
                    print(f"  🧑 检测到{len(faces)}个人脸 焦点:({face_cx},{face_cy})")
            
            # ── SIFT 锚点（主要定位源）──
            sift_x = self._find_sift_anchor(gray, axis='x')
            sift_y = self._find_sift_anchor(gray, axis='y')

            # ── 顶部内容检测（挂起的娃娃/展示品顶部有挂钩/挂牌）──
            # 内联检测避免方法调用的模块缓存问题
            _has_top_content = False
            try:
                sift_top = cv2.SIFT_create(nfeatures=200)
                kp_top = sift_top.detect(gray, None)
                if len(kp_top) >= 20:
                    top_count = sum(1 for p in kp_top if p.pt[1] < height * 0.03)
                    _has_top_content = (top_count >= 2)
            except Exception:
                pass
            
            # ── 人脸有效性协商验证 ──
            # 娃娃/玩偶的 Haar Cascade 人脸检测可能误检（帽子/发带/衣领），
            # 但完全拒绝下半区人脸也会误杀真实检测（如蹲姿/卧姿娃娃）。
            # 策略：人脸 V>55% 时，与 SIFT Y 交叉验证
            face_valid = False
            if has_face:
                if face_cy < height * 0.55:
                    face_valid = True  # 上半区 → 信任人脸
                elif sift_y is not None:
                    # 下半区 → 与 SIFT Y 协商：偏差<20% → 信任，否则误检
                    sift_v = sift_y / height
                    face_v = face_cy / height
                    if abs(face_v - sift_v) < 0.20:
                        face_valid = True
                        print(f"  🤝 人脸(V={face_v*100:.0f}%)与SIFT(V={sift_v*100:.0f}%)一致→信任人脸")
                    else:
                        print(f"  ⚠️ 人脸(V={face_v*100:.0f}%)与SIFT(V={sift_v*100:.0f}%)偏差大→误检")
                else:
                    print(f"  ⚠️ 人脸在下半区(V={face_cy/height*100:.0f}%)且无SIFT→误检")
            
            # ── 检测是否为全身构图的竖图（无有效人脸 + SIFT Y跨度 > 70%）──
            # 全身照需要更大的裁剪比例（88% vs 68%），否则会裁掉脚部
            is_full_body = False
            if not face_valid:
                try:
                    import numpy as _np
                    _sift = cv2.SIFT_create(nfeatures=200)
                    _kp = _sift.detect(gray, None)
                    if len(_kp) >= 10:
                        _y_vals = _np.array([_p.pt[1] for _p in _kp])
                        _y_span = _y_vals.max() - _y_vals.min()
                        is_full_body = _y_span > height * 0.70
                except Exception:
                    pass
            
            # ── 主体锚点综合（竖图人脸+SIFT 协同）──
            # 人脸检测对娃娃/玩偶经常误检（帽子、发带、衣领被判定为人脸），
            # 但 SIFT 也可能被背景/衣物纹理误导。两者互相校验：
            # - 人脸 V<55% 或与 SIFT Y 一致 → 信任人脸
            # - 人脸与 SIFT Y 严重不一致 → 误检，退回 SIFT
            # - SIFT 偏斜 → 退回图像中心
            # 横图: 人脸检测更不可靠（娃娃脸非真人），SIFT 优先
            if width <= height:
                if face_valid:
                    subj_x = face_cx
                    subj_y = face_cy
                    anchor_src = '人脸'
                elif has_face:
                    # 人脸无效（已在上面的协商验证中判定），退回 SIFT / 中心
                    if sift_x is not None:
                        if self._is_sift_skewed(gray, axis='x') or self._is_sift_skewed(gray, axis='y'):
                            subj_x, subj_y = width // 2, height // 2
                            anchor_src = '中心(SIFT偏斜)'
                            print(f"  ⚠️ SIFT分布严重偏斜，退回到画面中心定位")
                        else:
                            subj_x = sift_x
                            subj_y = sift_y if sift_y is not None else height // 2
                            anchor_src = 'SIFT'
                    else:
                        subj_x, subj_y = width // 2, height // 2
                        anchor_src = '中心'
                elif sift_x is not None:
                    # SIFT 偏斜检测：纹理分布极不均匀时，退回到画面中心
                    if self._is_sift_skewed(gray, axis='x') or self._is_sift_skewed(gray, axis='y'):
                        subj_x, subj_y = width // 2, height // 2
                        anchor_src = '中心(SIFT偏斜)'
                        print(f"  ⚠️ SIFT分布严重偏斜，退回到画面中心定位")
                    else:
                        subj_x = sift_x
                        subj_y = sift_y if sift_y is not None else height // 2
                        anchor_src = 'SIFT'
                else:
                    subj_x, subj_y = width // 2, height // 2
                    anchor_src = '中心'
            else:
                # 横图: SIFT 优先（人脸对娃娃不可靠）
                if sift_x is not None:
                    # 同样检测偏斜
                    if self._is_sift_skewed(gray, axis='x'):
                        subj_x = width // 2
                        subj_y = sift_y if sift_y is not None else height // 2
                        anchor_src = '中心X(SIFT偏斜)+SIFT Y'
                        print(f"  ⚠️ SIFT X分布严重偏斜，X退回到画面中心")
                    else:
                        subj_x = sift_x
                        subj_y = sift_y if sift_y is not None else height // 2
                        anchor_src = 'SIFT'
                elif has_face:
                    subj_x = face_cx
                    subj_y = face_cy
                    anchor_src = '人脸'
                else:
                    subj_x, subj_y = width // 2, height // 2
                    anchor_src = '中心'

            print(f"  🎯 锚点({anchor_src}): ({subj_x},{subj_y})"
                  f" H={subj_x/width*100:.0f}% V={subj_y/height*100:.0f}%")

            # ── 早期退出：主体构图已合理（居中），比例可接受，不裁剪 ──
            # 主体居中 + 比例偏差<15% → 不裁剪，保持原图比例直接放大
            input_aspect = width / height
            aspect_deviation = abs(input_aspect - target_aspect) / target_aspect
            h_pos = subj_x / width
            v_pos = subj_y / height
            subject_centered = 0.35 < h_pos < 0.65 and 0.25 < v_pos < 0.50
            ratio_close = aspect_deviation < 0.15
            
            if subject_centered and ratio_close:
                if aspect_deviation < 0.01:
                    reason = f"比例接近3:4({aspect_deviation:.2%})"
                else:
                    reason = f"比例偏差{aspect_deviation:.1%}(<15%), 主体居中保持原图"
                print(f"  ✅ 主体构图合理(H={h_pos:.0%} V={v_pos:.0%}), {reason}，直接放大")
                from PIL import Image
                result = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                # 保持原图比例，按目标尺寸缩放（不拉伸到3:4）
                # 以较长边匹配 target_size，短边等比缩放
                if input_aspect >= target_aspect:
                    new_w = target_size
                    new_h = int(target_size / input_aspect)
                else:
                    new_h = int(target_size / target_aspect)
                    new_w = int(new_h * input_aspect)
                result = result.resize((new_w, new_h), Image.LANCZOS)
                result.save(output_path, quality=92)
                return True

            # ── 策略选择 ──
            rotated = False
            crop_region = None

            # 标志位：宽松比例输出（不强制3:4）
            relaxed_output = False
            
            # ── 内容方向检测 ──
            # 判断当前图片内容是否已正确朝向，策略：
            #   1. 有人脸且人脸朝上 → 不旋转
            #   2. 图片含可读文字（MSER+Sobel检测）→ 不旋转（避免文字颠倒）
            #   3. 接近正方形且无法判断 → 保守不旋转
            _content_upright = False
            _near_square = abs(width - height) / max(width, height) < 0.15
            _has_text, _text_details = self._has_text_content(gray)

            if has_face:
                face_in_top_half = face_cy < height * 0.55
                if face_in_top_half:
                    _content_upright = True
                    print(f"  🧑 人脸已朝上（face_cy={face_cy}），不旋转")

            if not _content_upright and _has_text:
                # 含可读文字 → 保持原方向，避免文字颠倒
                _content_upright = True
                print(f"  📝 检测到文字内容 (MSER={_text_details['mser']}, "
                      f"SobelLines={_text_details['sobel_lines_pct']:.0%}, "
                      f"EdgeStrips={_text_details['edge_strips']})，保持原方向")

            if not _content_upright and _near_square:
                # 接近正方形且无明确朝向信号 → 保守保持原方向
                _content_upright = True
                print(f"  📐 接近正方形(边长差{abs(width-height)/max(width,height):.1%})，保守保持原方向")

            # ── 近方形文字图片保护 ──
            # 接近正方形的文字图片：强制3:4裁剪会切掉文字
            # 改为宽松比例输出（保持原图比例，仅缩放）
            if _has_text and _near_square and width > height:
                relaxed_output = True
                print(f"  🛡️ 近方形文字图片，切换为宽松比例模式（不强制3:4裁剪）")

            if width > height:
                # ── 横图：strip-crop 还是旋转？──
                fills_height = self._subject_fills_height(gray, width, height)

                # 内容保护：含文字或内容已正确朝向 → 跳过 strip-crop 和旋转
                if fills_height and _content_upright:
                    # 横图含文字且填满高度 → strip-crop 会切掉文字边缘
                    # 回退到内容驱动裁剪（策略A逻辑，保持全宽）
                    print(f"  🛡️ 横图含内容(文字/人脸)已正确朝向，跳过strip-crop，保持全宽")
                    fills_height = False  # 强制走策略C（不旋转分支）
                
                if fills_height:
                    # ── 策略 B: Strip-crop ──
                    strip_w = int(height * target_aspect)  # 竖条宽度 = 高度 × 3/4
                    anchor_frac = self._compute_strip_anchor_fraction(subj_x, width)
                    strip_left = max(0, subj_x - int(strip_w * anchor_frac))
                    strip_right = strip_left + strip_w
                    if strip_right > width:
                        strip_right = width
                        strip_left = width - strip_w

                    crop_region = (strip_left, 0, strip_w, height)
                    subject_in_crop_h = (subj_x - strip_left) / strip_w * 100
                    area_pct = strip_w * height / (width * height) * 100
                    side = '左' if anchor_frac < 0.45 else '右'
                    print(f"  ✂️ 直切竖条: x={strip_left}~{strip_right} ({strip_w}×{height})"
                          f" 占{area_pct:.0f}% 主体H={subject_in_crop_h:.0f}%")
                else:
                    # ── 策略 C: 旋转（或跳过）──
                    
                    # 内容已正确朝向 → 不旋转，直接全宽竖裁
                    if _content_upright:
                        # 确定跳过旋转的原因
                        if has_face and face_cy < height * 0.55:
                            skip_reason = '人脸朝上'
                        elif _has_text:
                            skip_reason = '含文字内容'
                        elif _near_square:
                            skip_reason = '近方形'
                        else:
                            skip_reason = '内容已正确朝向'
                        print(f"  ✅ [{skip_reason}] 跳过旋转")
                        # 直接做全宽竖裁（与旋转后逻辑相同，但不旋转图片）
                        if relaxed_output:
                            # 宽松模式：居中裁剪为接近3:4，保留更多内容
                            # 目标是保持原图比例，不强制切掉两侧
                            if input_aspect > target_aspect * 1.3:
                                # 明显横图 → 居中切到 ~1:1.2 比例
                                relaxed_crop_w = int(height * 0.9)
                                relaxed_crop_w = min(relaxed_crop_w, width)
                                crop_left = (width - relaxed_crop_w) // 2
                                crop_region = (crop_left, 0, relaxed_crop_w, height)
                                print(f"  📐 宽松横裁: x={crop_left}~{crop_left+relaxed_crop_w} ({relaxed_crop_w}×{height})")
                            else:
                                # 接近正方形 → 保持全图，仅缩放
                                crop_region = (0, 0, width, height)
                                print(f"  📐 近方形文字图片，保持全图({width}×{height})仅缩放")
                        else:
                            crop_h = int(width / target_aspect)
                            if crop_h > height:
                                crop_h = height
                                crop_w = int(crop_h * target_aspect)
                            else:
                                crop_w = width
                            
                            # 用SIFT锚点定位垂直位置
                            sift_y = self._find_sift_anchor(gray, axis='y')
                            subj_y = sift_y if sift_y is not None else height // 2
                            
                            anchor_v = 0.58
                            crop_top = max(0, subj_y - int(crop_h * anchor_v))
                            crop_bottom = crop_top + crop_h
                            if crop_bottom > height:
                                crop_bottom = height
                                crop_top = height - crop_h
                            
                            crop_region = (0, crop_top, crop_w, crop_h)
                            subject_in_crop_v = (subj_y - crop_top) / crop_h * 100
                            print(f"  📐 不旋转直裁: y={crop_top}~{crop_bottom} ({crop_w}×{crop_h}) 主体V={subject_in_crop_v:.0f}%")
                        # 设置标志，跳过下方的旋转代码
                        _skip_rotate = True
                    else:
                        _skip_rotate = False
                    
                    if not _skip_rotate:
                        orientation = self._detect_subject_orientation(gray)
                        if has_face:
                            rot_flag = self._pick_rotation(img, gray)
                        elif orientation == 'horizontal' or width > height * 1.25:
                            rot_flag = cv2.ROTATE_90_COUNTERCLOCKWISE
                        else:
                            rot_flag = cv2.ROTATE_90_CLOCKWISE
                        
                        rot_name = 'CCW' if rot_flag == cv2.ROTATE_90_COUNTERCLOCKWISE else 'CW'
                        print(f"  🔄 横图旋转{rot_name}90° ({width}×{height} → {height}×{width})")
                        
                        img = cv2.rotate(img, rot_flag)
                        gray = cv2.rotate(gray, rot_flag)
                        height, width = img.shape[:2]
                        rotated = True
                        
                        # 旋转后重新检测锚点
                        sift_x_rot = self._find_sift_anchor(gray, axis='x')
                        sift_y_rot = self._find_sift_anchor(gray, axis='y')
                        subj_x = sift_x_rot if sift_x_rot is not None else width // 2
                        subj_y = sift_y_rot if sift_y_rot is not None else height // 2
                        
                        # 全宽垂直裁剪
                        crop_h = int(width / target_aspect)
                        if crop_h > height:
                            crop_h = height
                            crop_w = int(crop_h * target_aspect)
                        else:
                            crop_w = width
                        
                        anchor_v = self._compute_vertical_anchor_after_rotate(gray)
                        crop_top = max(0, subj_y - int(crop_h * anchor_v))
                        crop_bottom = crop_top + crop_h
                        if crop_bottom > height:
                            crop_bottom = height
                            crop_top = height - crop_h
                        
                        crop_region = (0, crop_top, crop_w, crop_h)
                        subject_in_crop_v = (subj_y - crop_top) / crop_h * 100
                        print(f"  🎨 旋转后裁剪: y={crop_top}~{crop_bottom} ({crop_w}×{crop_h})"
                              f" 主体V={subject_in_crop_v:.0f}%")
                    else:
                        # 已在前面的 if _content_upright 分支处理了 crop_region，这里跳过
                        pass
            else:
                # ── 策略 A: 竖图内容驱动裁剪 ──
                _, _, bias_side, left_bias, right_bias = self._compute_subject_horizontal_bias(
                    gray, width, height
                )

                # 裁剪高度: 全身照用 88%，半身/面部照用 68%
                if is_full_body:
                    crop_h_src = int(height * 0.88)
                    # 主体锚点位置判断:
                    # - 锚点偏下(>58%): 头部纹理少(挂环/帽子单色)→需要更多顶部空间
                    # - 锚点偏上: 正常全身照，保持原策略
                    sift_y_frac = subj_y / height
                    if sift_y_frac > 0.58:
                        target_subj_v = 0.48  # 主体在裁剪区 48%（大幅偏上，保留挂环/头部）
                        print(f"  📐 全身构图(SIFT Y偏下={sift_y_frac:.0%})，裁剪比例 88%，顶部优先")
                    else:
                        target_subj_v = 0.58  # 主体锚点在裁剪区 58%（偏上，留头顶空间）
                        print(f"  📐 全身构图，裁剪比例 88%")

                    # 正方形/近正方形输入(ratio>0.90):
                    # 强制3:4 + 全高裁剪，确保玩偶完整不被裁切
                    # 目标：crop_h=全高，crop_w=全高×3/4，水平居中
                    if input_aspect > 0.90:
                        crop_h_src = height  # 全高：不裁切玩偶
                        crop_w_src = int(crop_h_src * target_aspect)
                        # 主体偏上：全高裁剪时保留更多顶部空间
                        target_subj_v = 0.45 if sift_y_frac > 0.55 else 0.50
                        print(f"  📐 正方形全身照，全高3:4裁剪(crop_h=全高, crop_w={crop_w_src})")
                    else:
                        crop_w_src = int(crop_h_src * target_aspect)
                else:
                    # 顶部有内容（挂钩/挂牌）→ 聚焦上半部分，缩小裁剪范围
                    if _has_top_content:
                        crop_h_src = int(height * 0.58)
                        target_subj_v = 0.58
                        print(f"  📐 顶部有挂钩，裁剪比例 58%")
                    else:
                        crop_h_src = int(height * 0.68)
                        target_subj_v = 0.55  # 默认: 主体在裁剪区 55%（偏上）
                    crop_w_src = int(crop_h_src * target_aspect)
                if crop_w_src > width:
                    crop_w_src = width
                    crop_h_src = int(crop_w_src / target_aspect)

                # 水平定位：主体锚点决定裁剪偏移
                # 以画面中线(50%)为界，主体在哪侧就保留哪侧背景
                if subj_x > width * 0.50:
                    # 主体靠右 → 裁左保右
                    target_subj_h = 0.32  # 主体在裁剪区 32% 处
                    crop_left = max(0, subj_x - int(crop_w_src * target_subj_h))
                    keep_side = '右'
                elif subj_x < width * 0.50:
                    # 主体靠左 → 裁右保左
                    target_subj_h = 0.68  # 主体在裁剪区 68% 处(偏右留左)
                    crop_left = max(0, subj_x - int(crop_w_src * target_subj_h))
                    keep_side = '左'
                else:
                    # 主体居中 → 对称裁剪
                    crop_left = max(0, subj_x - crop_w_src // 2)
                    keep_side = '中'

                crop_right_est = crop_left + crop_w_src
                if crop_right_est > width:
                    crop_right_est = width
                    crop_left = width - crop_w_src

                # 垂直定位：主体在裁剪区（上文已根据构图类型设定 target_subj_v）
                crop_top = max(0, subj_y - int(crop_h_src * target_subj_v))

                # 顶部内容保护：挂起的娃娃/展示品（顶部有挂钩/挂牌等）
                # SIFT 在顶部 3% 有 ≥2 个特征点 → 顶部有视觉内容需保留
                if width <= height and _has_top_content:
                    max_top_crop = int(height * 0.02)
                    if crop_top > max_top_crop:
                        crop_top = max_top_crop
                        print(f"  🔝 检测到顶部内容(挂钩/挂牌)，裁剪起点限在顶部{max_top_crop/height:.1%}")

                crop_bottom_est = crop_top + crop_h_src
                if crop_bottom_est > height:
                    crop_bottom_est = height
                    crop_top = height - crop_h_src

                crop_region = (crop_left, crop_top, crop_w_src, crop_h_src)
                subj_h_pct = (subj_x - crop_left) / crop_w_src * 100
                subj_v_pct = (subj_y - crop_top) / crop_h_src * 100
                area_pct = crop_w_src * crop_h_src / (width * height) * 100
                print(f"  🎨 竖图裁剪(保留{keep_side}侧): {crop_w_src}×{crop_h_src}"
                      f" 占{area_pct:.0f}% 主体H={subj_h_pct:.0f}% V={subj_v_pct:.0f}%")

            # ── 执行裁剪 ──
            crop_left, crop_top, crop_w, crop_h = crop_region
            cropped = img[crop_top:crop_top + crop_h, crop_left:crop_left + crop_w]

            # ── 缩放到目标尺寸 ──
            if relaxed_output:
                # 宽松比例：保持裁剪区的自然比例，不强制3:4
                # 以较长边对齐目标尺寸
                crop_aspect = crop_w / crop_h
                k = round(target_size / 3)
                if crop_aspect >= target_aspect:
                    final_w = k * 3
                    final_h = int(final_w / crop_aspect)
                else:
                    final_h = k * 4
                    final_w = int(final_h * crop_aspect)
                relaxed_ratio = final_w / final_h
                print(f"  ✅ AI裁剪完成: {os.path.basename(output_path)} [宽松比例]"
                      f" ({final_w}x{final_h}, ratio={relaxed_ratio:.2f})")
            else:
                k = round(target_size / 3)
                final_w = k * 3
                final_h = k * 4
            resized = cv2.resize(
                cropped,
                (final_w, final_h),
                interpolation=cv2.INTER_LANCZOS4
            )

            # ── Unsharp Mask 锐化 ──
            blurred = cv2.GaussianBlur(resized, (0, 0), 1.5)
            resized = cv2.addWeighted(resized, 1.6, blurred, -0.6, 0)

            # ── 保存 ──
            cv2.imwrite(output_path, resized, [cv2.IMWRITE_JPEG_QUALITY, 98])

            tag = "🔄旋转→竖版" if rotated else ("宽松比例" if relaxed_output else "竖版")
            print(f"  ✅ AI裁剪完成: {os.path.basename(output_path)} [{tag}]"
                  f" ({final_w}x{final_h}, {'ratio=' + str(round(final_w/final_h, 2)) if relaxed_output else '精确3:4'})")
            return output_path

        except Exception as e:
            print(f"  ❌ AI裁剪失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def upscale_image(self, image_path: str, output_path: str, factor: int = 2) -> bool:
        """高清放大图片（使用Pillow Lanczos算法）"""
        try:
            from PIL import Image
            
            img = Image.open(image_path)
            width, height = img.size
            
            new_width = width * factor
            new_height = height * factor
            
            # 使用Lanczos算法进行高质量放大
            img_upscaled = img.resize((new_width, new_height), Image.LANCZOS)
            img_upscaled.save(output_path, quality=95)
            
            print(f"  ✅ HD放大完成: {os.path.basename(output_path)} ({factor}x, {new_width}x{new_height})")
            return True
            
        except Exception as e:
            print(f"  ❌ 放大失败: {e}")
            return False
    
    def process_images(self,
                     image_paths: List[str],
                     output_dir: str,
                     crop_ratio: str = "4:3",
                     upscale_factor: int = 2) -> List[str]:
        """
        AI智能批量处理图片（固定竖版4:3比例）

        流程：
        1. AI智能裁剪（识别人脸/主体，竖版4:3比例）
        2. 高清放大（Lanczos算法）
        """
        print(f"\n{'='*60}")
        print(f"  🤖 AI智能图片处理")
        print(f"{'='*60}")
        print(f"  📷 待处理: {len(image_paths)} 张图片")
        print(f"  🔲 裁剪比例: {crop_ratio} (竖版, 高:宽=4:3)")
        print(f"  🔍 放大倍数: {upscale_factor}x (HD)")
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        processed_images = []
        
        for i, image_path in enumerate(image_paths):
            # 检查取消
            if self.cancel_checker and self.cancel_checker():
                print(f"  🚫 处理取消! 已完成 {len(processed_images)} 张")
                break
            
            filename = os.path.basename(image_path)
            name, ext = os.path.splitext(filename)
            
            print(f"\n  [{'■'*(i+1)}{' '*(len(image_paths)-i-1)}] 处理 {i+1}/{len(image_paths)}: {filename}")
            
            # 步骤1: AI智能裁剪
            cropped_path = os.path.join(output_dir, f"{name}_ai_crop{ext}")
            crop_result = self.ai_smart_crop(image_path, cropped_path, ratio=crop_ratio, target_size=1600)
            
            if not crop_result:
                print(f"  ⚠️  AI裁剪失败，跳过此图")
                continue
            
            # 步骤2: 高清放大
            processed_path = os.path.join(output_dir, f"{name}_processed{ext}")
            self.upscale_image(cropped_path, processed_path, upscale_factor)
            
            processed_images.append(processed_path)
            print(f"  ✅ 完成: {os.path.basename(processed_path)}")
        
        print(f"\n{'='*60}")
        print(f"  ✅ AI处理完成: {len(processed_images)}/{len(image_paths)} 张")
        print(f"{'='*60}")
        
        return processed_images


def test_ai_processor():
    """测试AI图片处理器（固定竖版4:3比例）"""
    print("=" * 80)
    print("  测试AI智能图片处理器（固定竖版4:3比例）")
    print("=" * 80)

    # 测试图片路径：优先用环境变量，否则用项目中的测试图片
    import os
    test_image = os.getenv('TEST_IMAGE_PATH', '')
    if not test_image or not os.path.exists(test_image):
        # 尝试项目内的测试数据
        project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidates = [
            os.path.join(project_dir, 'tests', 'test_data', 'test_doll.jpg'),
            os.path.join(project_dir, 'output', 'test_inputs', 'test_doll.jpg'),
        ]
        test_image = None
        for c in candidates:
            if os.path.exists(c):
                test_image = c
                break
        if not test_image:
            print("❌ 未找到测试图片！请设置环境变量 TEST_IMAGE_PATH 指向一张图片")
            print("   用法: TEST_IMAGE_PATH=/path/to/image.jpg python -m image_processor.processor")
            return False

    if not os.path.exists(test_image):
        print(f"❌ 测试图片不存在: {test_image}")
        return False

    output_dir = os.path.join(tempfile.gettempdir(), "test_ai_processor")
    os.makedirs(output_dir, exist_ok=True)

    # 创建AI处理器
    processor = AIImageProcessor()

    # 测试固定竖版4:3比例的AI裁剪
    output_file = os.path.join(output_dir, "ai_test_4x3.jpg")
    print(f"\n测试比例: 4:3（竖版, 高:宽=4:3）")
    result = processor.ai_smart_crop(test_image, output_file, ratio="4:3", target_size=800)

    if result:
        print("\n✅ AI图片处理器测试通过! (竖版 4:3)")
        return True
    else:
        print("\n❌ AI图片处理器测试失败!")
        return False


if __name__ == "__main__":
    test_ai_processor()

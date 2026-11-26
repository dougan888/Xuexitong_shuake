# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
import time
from selenium.webdriver.common.by import By
from task.tool.common import Common


def parse_duration_seconds(duration_text: str) -> int:
    """将 'MM:SS' 或 'HH:MM:SS' 时长字符串解析为总秒数。"""
    parts = [p.strip() for p in (duration_text or "").replace("-", "").split(":") if p.strip()]
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return 0
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return nums[0] if len(nums) == 1 else 0


class Audio(Common):
    def __init__(self,driver,iframe_element,course_name):
        super().__init__(driver,iframe_element,'音频',course_name)
    def start(self):
        self.driver.switch_to.frame(self.iframe)
        play_button = self.driver.find_element(By.CSS_SELECTOR, '[class="vjs-play-control vjs-control vjs-button"]')
        play_button.click()
        vjs_duration = self.driver.find_element(By.CLASS_NAME, "vjs-duration-display")
        print('当前音频时长为{}'.format(vjs_duration.text),flush=True)
        total_seconds = parse_duration_seconds(vjs_duration.text)
        fast_forward_num = total_seconds // 10
        vjs_fast_forward_button = self.driver.find_element(By.ID, "vjs-fast-forward-button")
        for i in range(fast_forward_num):
            vjs_fast_forward_button.click()
            time.sleep(0.1)
        # 检测是否完成播放
        while True:
            self.driver.switch_to.default_content()
            self.driver.switch_to.frame(self.driver.find_element(By.CSS_SELECTOR, '[id="iframe"]'))
            if self.check_audio_finished():
                break
            time.sleep(1)
def play_audio(driver,iframe_element,course_name):
    audio = Audio(driver,iframe_element,course_name)
    audio.main()


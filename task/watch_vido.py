# Copyright (c) 2025 Mortal004
# All rights reserved.
# This software is provided for non-commercial use only.
# For more information, see the LICENSE file in the root directory of this project.
import json
import random
from selenium.common import  NoAlertPresentException
import time
import ast

from core.browser_engine import apply_playback_speed
from core.config_manager import ConfigManager
from core.config_manager import is_ai_mode
from task.tool.DeepSeekAsk import DeepSeekAsk
from task.tool import color
from selenium.webdriver.common.by import By
import itertools

from task.tool.common import save_record
from task.tool.face import delete_face_popup

drag_progress_condition = True


def detect_video_drag_restriction(driver) -> tuple[bool, str]:
    """静态检测当前视频 iframe 是否开启了禁止拖拽 / 禁止快进限制。"""
    js = r"""
    function isTruthyFlag(val) {
        return val === true || val === 'true' || val === 1 || val === '1';
    }
    try {
        var fe = window.frameElement;
        if (fe) {
            var rawData = fe.getAttribute('data');
            if (rawData) {
                try {
                    var parsed = JSON.parse(rawData);
                    if (isTruthyFlag(parsed.fastforward) || isTruthyFlag(parsed.isdrag)) {
                        return [true, 'iframe data 标记禁止快进'];
                    }
                } catch (e) {}
            }
            var objId = fe.getAttribute('objectid') || fe.getAttribute('data-objectid') || '';
            try {
                var pArg = window.parent && window.parent.mArg;
                if (pArg) {
                    if (pArg.defaults && isTruthyFlag(pArg.defaults.fastforward)) {
                        return [true, '课程默认设置禁止快进'];
                    }
                    if (Array.isArray(pArg.attachments)) {
                        for (var i = 0; i < pArg.attachments.length; i++) {
                            var att = pArg.attachments[i] || {};
                            var prop = att.property || {};
                            var matchId = objId && (att.objectId === objId || prop.objectid === objId);
                            if (matchId && isTruthyFlag(prop.fastforward)) {
                                return [true, '该视频属性标记禁止快进'];
                            }
                        }
                    }
                }
            } catch (e) {}
        }
    } catch (e) {}
    try {
        var prog = document.querySelector('.vjs-progress-control');
        if (prog) {
            var style = window.getComputedStyle(prog);
            var cls = (prog.className || '').toString();
            if (style.pointerEvents === 'none' || style.display === 'none' || style.visibility === 'hidden' ||
                cls.indexOf('disable') !== -1 || cls.indexOf('no-drag') !== -1) {
                return [true, '播放器进度条已被禁用'];
            }
        }
    } catch (e) {}
    return [false, ''];
    """
    try:
        res = driver.execute_script(js)
        if isinstance(res, (list, tuple)) and len(res) >= 2:
            return bool(res[0]), str(res[1] or '')
    except Exception:
        pass
    return False, ''


def click_video_progress_end(driver, pass_vido) -> str:
    """安全执行秒过视频：先静态预判防拖拽，再小步探测是否被回弹，最后拖至结尾前 3 秒。

    返回值: 'skipped' | 'restricted' | 'dragged'
    """
    global drag_progress_condition
    if not pass_vido or not drag_progress_condition:
        return 'skipped'

    drag_progress_condition = False
    restricted, reason = detect_video_drag_restriction(driver)
    if restricted:
        print(color.yellow(f'⚠️ 检测到该视频开启了防拖拽/观看时长限制（{reason}），已跳过秒过，改为正常播放'), flush=True)
        return 'restricted'

    # 等待视频元数据加载就绪
    meta = None
    for _ in range(6):
        try:
            meta = driver.execute_script("""
                var v = document.querySelector('video');
                if (!v || !isFinite(v.duration) || v.duration <= 0) return null;
                return [Number(v.currentTime || 0), Number(v.duration)];
            """)
            if meta:
                break
        except Exception:
            pass
        time.sleep(0.5)

    if not meta:
        print(color.yellow('⚠️ 视频元数据尚未就绪，跳过秒过，改为正常播放'), flush=True)
        return 'skipped'

    cur_t, duration = float(meta[0]), float(meta[1])
    if duration <= 5:
        return 'skipped'

    # 第二道防线：小步快进探测是否被平台回弹或拦截
    if duration > 30:
        probe_t = min(duration - 5.0, cur_t + 20.0)
        try:
            driver.execute_script("""
                var v = document.querySelector('video');
                if (v) { v.currentTime = arguments[0]; }
            """, probe_t)
        except Exception:
            print(color.yellow('⚠️ 无法操作视频进度条，已放弃秒过，改为正常播放'), flush=True)
            return 'restricted'

        time.sleep(1.2)
        try:
            after_probe = driver.execute_script("""
                var v = document.querySelector('video');
                var toast = document.body ? (document.body.innerText || '') : '';
                var hasWarn = toast.indexOf('不能拖动') !== -1 || toast.indexOf('禁止拖动') !== -1 || toast.indexOf('不允许拖动') !== -1 || toast.indexOf('不可快进') !== -1;
                if (!v) return [0, true, hasWarn];
                return [Number(v.currentTime || 0), Boolean(v.paused), hasWarn];
            """)
        except Exception:
            after_probe = None

        if not after_probe:
            return 'restricted'
        after_t, _paused, has_warn = float(after_probe[0]), bool(after_probe[1]), bool(after_probe[2])
        if has_warn or after_t < probe_t - 5.0:
            print(color.yellow('⚠️ 探测到该视频禁止拖动进度条，已自动放弃秒过，恢复正常播放'), flush=True)
            try:
                driver.execute_script("""
                    var v = document.querySelector('video');
                    if (v) { v.play().catch(function(){}); }
                """)
            except Exception:
                pass
            return 'restricted'

    target_t = max(0.0, duration - 3.0)
    print(color.green('该视频支持拖动进度条，正在秒过至结尾前 3 秒'), flush=True)
    try:
        driver.execute_script("""
            var v = document.querySelector('video');
            if (v) {
                v.currentTime = arguments[0];
                v.play().catch(function(){});
            }
        """, target_t)
    except Exception:
        return 'restricted'
    return 'dragged'
def generate_combinations_list(input_list):
    """
    返回列表形式的组合，完整组合放在第一位
    """
    n = len(input_list)

    if n == 3:
        # 三者都出现的情况（放在第一位）
        triple = [input_list.copy()]
        # 两两组合的所有可能
        pairs = [list(combo) for combo in itertools.combinations(input_list, 2)]
        return triple + pairs

    elif n == 4:
        # 取四个元素的情况（放在第一位）
        quadruple = [input_list.copy()]
        # 取三个元素的所有可能
        pairs = [list(combo) for combo in itertools.combinations(input_list, 2)]
        triples = [list(combo) for combo in itertools.combinations(input_list, 3)]
        return quadruple + triples + pairs
    else:
        return [input_list]

def check_internet(driver):
    try:
        internet_choice=driver.find_element(By.CSS_SELECTOR,"[class='ans-vjserrdisplay-opts']")
        # print(color.red('网络异常'), flush=True)
        choice_list=internet_choice.find_elements(By.CSS_SELECTOR,"[name='ans-vjserrdisplay-opt']")
        for choice in choice_list:
            choice.click()
    except:
        pass

def get_answer(API,question,typ):
    answer = []
    try:
        answer = DeepSeekAsk(API, question, typ)
    except Exception as e:
        print(f'答题时出错了{e}',flush=True)
    return answer

def finish_video_question(options_txt,options,answer,question_type):
    answer_num = []
    option_num = 0
    if question_type == '单选题' or question_type == '判断题':
        for option in options_txt:
            if answer[0] in option:
                break
            option_num += 1
        answer_num.append(option_num)
    elif question_type == '多选题':
        if len(answer) == 1:
            lst = answer[0]
        else:
            lst = answer
        for option in options_txt:
            for ans in lst:
                if ans in option:
                    answer_num.append(option_num)
            option_num += 1
        answer_num = list(set(answer_num))
    # 点击正确答案
    for ans in answer_num:
        checked=options[ans].find_elements(By.CSS_SELECTOR,'[checked="checked"]')
        if not checked:
            options[ans].click()
            time.sleep(1)
        else:
            print(color.yellow(f'已选择选项{ans}'), flush=True)
            continue

def check_video_question(driver,API,video_title_choice):
    try:
        element=driver.find_element(By.CLASS_NAME,'tkTopic')
        print(color.yellow('已检测到视频中有题目'), flush=True)
        question_title = element.find_element(By.CLASS_NAME, 'tkItem_title').text
        try:
            question_type=element.find_element(By.CLASS_NAME,'tkTopic_type').text
        except:
            question_type=element.find_element(By.CLASS_NAME,'tkTopic_title').text
        options = element.find_element(By.CLASS_NAME, 'tkItem_ul')
        options = options.find_elements(By.TAG_NAME, 'li')
        options_txt=[option.text for option in options]
        submit = element.find_element(By.ID, 'videoquiz-submit')
        if is_ai_mode(video_title_choice):
            answer = get_answer(API,question_title+'\n'+str(options_txt),question_type)
            if type(answer) is str:
                try:
                    answer = ast.literal_eval(answer)  # 转换为列表
                except:
                    answer = [answer]
            if not answer:
                print(color.red(f'答题失败,无答案'), flush=True)
                return
            else:
                finish_video_question(options_txt,options,answer,question_type)
                submit.click()
        #随机答题
        try:
            if question_type=='单选题' or question_type=='判断题':
                for option in options:
                    option.click()
                    #提交
                    submit.click()
            elif question_type=='多选题':
                answer_lost=generate_combinations_list(options)
                last_ans_set=set()
                for answer in answer_lost:
                    now_ans_set=set(answer)
                    # 使用 ^ 运算符计算对称差集
                    different_elements = now_ans_set ^ last_ans_set
                    for option in different_elements:
                        option.click()
                    last_ans_set=now_ans_set
                    #提交
                    submit.click()
        except:
            pass
        #继续学习
        try:
            continue_learn=element.find_element(By.ID,'videoquiz-continue')
            continue_learn.click()
        except :
            pass
        try:
            return_video=driver.find_element(By.CSS_SELECTOR, '[class="bntWhiteBorder ans-videoquiz-back fr"]')
            return_video.click()
        except:
            pass
    except:
        return

def check_vido_play(driver, last_time, current_time,speed,pass_face,vido_iframe, play_state=None):
    if play_state is None:
        play_state = {'pause_count': 0, 'pause_start_time': 0.0}
    cfg = ConfigManager()
    account_info = cfg.load_account()
    if last_time == current_time and current_time != '':
        pause_duration = time.time() - play_state['pause_start_time']
        play_state['pause_count'] += 1
        if play_state['pause_count'] >= 10 and int(speed) == 1:
            raise Exception('视频播放异常：连续 10 秒无法恢复播放')
        elif play_state['pause_count'] == 3 and int(speed) >= 2:
            try:
                if int(speed) > 2:
                    print(color.red('当前视频已被设置不能调节高倍数，现在将倍数调至2倍'), flush=True)
                    new_speed = 2
                    account_info['speed'] = '2'
                else:
                    new_speed = 1
                    print(color.red('当前视频已被设置不能调节高倍数，现在将倍数调至1倍'), flush=True)
                    account_info['speed'] = '1'
                apply_playback_speed(driver, new_speed)
                print(color.green('调节成功'), flush=True)
                try:
                    driver.find_element(By.CSS_SELECTOR,
                                        '[class="vjs-play-control vjs-control vjs-button vjs-paused"]').click()
                except Exception:
                    driver.execute_script("""
                        var v = document.querySelector('video');
                        if (v) { v.play().catch(function(){}); }
                    """)
            except Exception:
                pass
            cfg.save_account(account_info)
        elif pause_duration >= 2 and play_state['pause_count'] != 3:
            try:
                print(color.red('当前视频播放被暂停,点击继续播放'), flush=True)
                driver.find_element(By.CSS_SELECTOR,
                                    '[class="vjs-play-control vjs-control vjs-button vjs-paused"]').click()
            except Exception:
                try:
                    driver.execute_script("""
                        var v = document.querySelector('video');
                        if (v) { v.play().catch(function(){}); }
                    """)
                except Exception:
                    print(color.red('点击失败'), flush=True)
                    driver.switch_to.default_content()
                    delete_face_popup(driver, pass_face)
                    driver.switch_to.frame('iframe')
                    driver.switch_to.frame(vido_iframe)
            play_state['pause_start_time'] = time.time()
    else:
        play_state['pause_start_time'] = 0.0
        play_state['pause_count'] = 0

def handle_video_error_alert(driver):
    try:
        alert = driver.switch_to.alert
        alert_text = alert.text
        if "视频播放异常" in alert_text:
            print(color.red("检测到视频播放异常弹窗，尝试刷新页面..."))
            alert.accept()
            time.sleep(2)
            driver.refresh()
            # 刷新后需要重新进入 iframe，具体逻辑根据实际情况补充
            raise Exception('视频播放异常')
        else:
            alert.accept()
            raise Exception('视频播放异常')
    except NoAlertPresentException:
        return

def check_vido_finish(driver,i,time_start,vido_iframe,lock_screen,API,video_title_choice,speed,pass_face,review,dragged_once=False):
    last_time = 0
    h = 0
    play_state = {'pause_count': 0, 'pause_start_time': 0.0}
    # 判断是否完成任务
    while True:
        time.sleep(1)
        # 每次切换前先处理可能存在的弹窗
        # handle_video_error_alert(driver)
        driver.switch_to.default_content()
        driver.switch_to.frame('iframe')
        elements2 = driver.find_elements(By.CSS_SELECTOR, '.ans-job-icon-clear, .ans-job-icon')
        parent_element2_class = ''
        txt = ''
        if i < len(elements2):
            element2 = elements2[i]
            parent_element2 = element2.find_element(By.XPATH, "..")
            parent_element2_class = parent_element2.get_attribute("class") or ''
            txt = element2.get_attribute('aria-label') or ''
        if (txt == '任务点已完成' or 'ans-job-finished' in parent_element2_class) and not review:
            print(color.green(f'已完成第{i + 1}个视频'), flush=True)
            time_end = time.time()
            print(color.green('总共耗费了%.2f秒.' % (time_end - time_start)), flush=True)
            sleep_time=random.randint(2,5)
            print(color.yellow(f'等待{sleep_time}秒后开始下一个任务点'), flush=True)
            time.sleep(sleep_time)
            break
        else:
            driver.switch_to.default_content()
            driver.switch_to.frame('iframe')
            driver.switch_to.frame(vido_iframe)
            check_internet(driver)
            check_video_question(driver,API,video_title_choice)
            element = driver.find_element(By.CLASS_NAME, 'vjs-current-time-display')
            current_time = element.text
            element = driver.find_element(By.CLASS_NAME, 'vjs-duration-display')
            total_time = element.text
            if total_time == '' or total_time == '0:00':
                total_time='1'
            check_vido_play(driver, last_time, current_time,speed,pass_face,vido_iframe, play_state)
            last_time = current_time
            if current_time == total_time and not review:
                if h == 0:
                    h += 1
                    if dragged_once:
                        print(color.yellow('⚠️ 该视频存在观看时长限制（如要求观看≥90%），秒过无效，自动从头正常播放'), flush=True)
                    else:
                        print(color.yellow('视频已播放完毕，但任务点仍未完成，开始重播'), flush=True)
                    try:
                        driver.execute_script("""
                            var v = document.querySelector('video');
                            if (v) { v.currentTime = 0; v.play().catch(function(){}); }
                        """)
                        last_time = ''
                        play_state['pause_count'] = 0
                        play_state['pause_start_time'] = 0.0
                    except Exception:
                        try:
                            driver.find_element(By.CSS_SELECTOR,
                                                '[class="vjs-play-control vjs-control vjs-button vjs-paused vjs-ended"]').click()
                        except Exception:
                            print(color.red('点击重播失败'), flush=True)
                else:
                    print(color.green(f'已完成第{i + 1}个视频（已重播1次，避免无限循环）'), flush=True)
                    time_end = time.time()
                    print(color.green('总共耗费了%.2f秒.' % (time_end - time_start)), flush=True)
                    break
            elif current_time == total_time and review:
                print(color.yellow('视频已播放完毕'), flush=True)
                break
    return True

def _play_video_iframe(driver, idx, vido_iframe, course_name, lock_screen, API, video_title_choice, pass_vido, speed, pass_face, review):
    driver.execute_script("arguments[0].scrollIntoView();", vido_iframe)
    driver.switch_to.frame(vido_iframe)
    print(color.green(f'开始播放第{idx + 1}个视频'), flush=True)
    time_start = time.time()
    try:
        driver.find_element(By.CLASS_NAME, 'vjs-big-play-button').click()
    except Exception:
        pass
    driver.switch_to.default_content()
    delete_face_popup(driver, pass_face)
    driver.switch_to.frame('iframe')
    driver.switch_to.frame(vido_iframe)

    try:
        driver.find_element(By.CLASS_NAME, 'writeNote_vid_blue').click()
    except Exception:
        pass
    try:
        print(color.blue('调节音量'), flush=True)
        driver.find_element(By.XPATH, '//*[@id="video"]/div[6]/div[6]').click()
        print(color.green('调节成功'), flush=True)
    except Exception:
        print(color.yellow('未找到音量，或已经调节'), flush=True)

    time.sleep(1)
    element = driver.find_element(By.CLASS_NAME, 'vjs-duration-display')
    total_time = element.text
    if total_time == '' or total_time == '0:00':
        print(color.red('获取视频总时长失败'), flush=True)
    else:
        print(color.green(f'该视频总时长为：{total_time}'), flush=True)
    drag_status = click_video_progress_end(driver, pass_vido)
    print(color.yellow('请不要将窗口最小化，这有可能导致脚本异常\n视频播放完毕会自动跳转\n正在观看视频中……'), flush=True)
    driver.switch_to.default_content()
    driver.switch_to.frame('iframe')
    check_vido_finish(
        driver, idx, time_start, vido_iframe, lock_screen, API, video_title_choice,
        speed, pass_face, review, dragged_once=(drag_status == 'dragged'),
    )
    save_record(driver, course_name, time, vido_iframe, '视频')


def study_page(driver, course_name, lock_screen, API, video_title_choice, pass_vido, speed, pass_face, review):
    global drag_progress_condition
    driver.switch_to.default_content()
    driver.switch_to.frame('iframe')
    elements1 = driver.find_elements(By.CSS_SELECTOR, '.ans-job-icon-clear, .ans-job-icon')
    print(color.magenta(f'已检测到{len(elements1)}个视频包含有任务点'), flush=True)

    if not elements1 and review:
        video_iframes = driver.find_elements(
            By.CSS_SELECTOR, 'iframe.ans-insertvideo-online, iframe[src*="/ananas/modules/video/"]'
        )
        if video_iframes:
            print(color.red('复习模式，重新刷视频'), flush=True)
            for idx, vido_iframe in enumerate(video_iframes):
                drag_progress_condition = True
                _play_video_iframe(driver, idx, vido_iframe, course_name, lock_screen, API,
                                   video_title_choice, pass_vido, speed, pass_face, review)
                driver.switch_to.default_content()
                driver.switch_to.frame('iframe')
        print(color.green('所有视频均已完成'), flush=True)
        return

    for i, element1 in enumerate(elements1):
        drag_progress_condition = True
        parent_element = element1.find_element(By.XPATH, "..")
        try:
            parent_element_class = parent_element.get_attribute("class") or ''
            txt = element1.get_attribute('aria-label') or ''
        except Exception:
            txt = ''
            parent_element_class = ''
        is_unfinished = (
            'ans-job-finished' not in parent_element_class
            and (txt == '任务点未完成' or 'ans-attach-ct' in parent_element_class)
        )
        if is_unfinished or review:
            vido_iframe = element1.find_element(By.XPATH, "following-sibling::iframe[1]")
            _play_video_iframe(driver, i, vido_iframe, course_name, lock_screen, API,
                               video_title_choice, pass_vido, speed, pass_face, review)
        driver.switch_to.default_content()
        driver.switch_to.frame('iframe')
    print(color.green('所有视频均已完成'), flush=True)
    return

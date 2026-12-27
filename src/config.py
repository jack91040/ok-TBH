import os

from ok import ConfigOption

version = "dev"
# 不需要修改 version，GitHub Action 打包时会自动修改

gui_config = {
    'type': 'qt',
    'window_size': {
        'width': 1200,
        'height': 800,
        'min_width': 600,
        'min_height': 450,
    },
}

stash_cooldown_option = ConfigOption(
    '存仓公共设置',
    {
        'FULL 冷却(秒)': 20.0,
    },
    description='棕色宝箱满仓（INVEN FULL）时的公共冷却',
)

config = {
    'custom_tasks': True,
    'debug': False,
    'gui': gui_config,
    'config_folder': 'configs',
    'global_configs': [stash_cooldown_option],
    'gui_icon': 'icons/icon.png',
    'wait_until_before_delay': 0,
    'wait_until_check_delay': 0,
    'wait_until_settle_time': 0,
    'windows': {  # TaskBarHero 是 Unity 窗口；后台截图，鼠标/键盘需前台
        'exe': ['TaskBarHero.exe'],
        'hwnd_class': 'UnityWndClass',
        # TBH 实测：后台消息鼠标无效；真实鼠标(Pynput)与前台按键有效
        'interaction': ['Pynput'],
        'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
        'check_hdr': False,
        'force_no_hdr': False,
        'require_bg': True,
    },
    'start_timeout': 120,
    # 不设 supported_resolution：窗口不是 16:9（实测 1940x1784），坐标按帧尺寸比例换算
    'links': {  # TODO: GitHub 仓库确定后替换 jack91040
        'default': {
            'github': 'https://github.com/jack91040/ok-TBH',
            'share': 'https://github.com/jack91040/ok-TBH',
            'faq': 'https://github.com/jack91040/ok-TBH',
        }
    },
    'screenshots_folder': "screenshots",
    'gui_title': 'TBH Auto',
    'template_matching': {
        'coco_feature_json': os.path.join('ok_templates', 'coco_annotations.json'),
        'template_folder': os.path.join('assets', 'templates'),
        'default_horizontal_variance': 0.002,
        'default_vertical_variance': 0.002,
        'default_threshold': 0.8,
    },
    'version': version,
    'my_app': ['src.globals', 'Globals'],
    'onetime_tasks': [],  # 不注册 ok-script 自带的 DiagnosisTask（它依赖 ocr 配置，本项目不用 OCR）
    'trigger_tasks': [
        ["src.tasks.AutoChestTask", "AutoChestTask"],
        ["src.tasks.AutoStashTask", "AutoStashTask"],
        ["src.tasks.AutoSynthTask", "AutoSynthTask"],
    ],
}

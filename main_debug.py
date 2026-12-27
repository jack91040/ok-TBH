import ok
from src.config import config
from src.patches import apply_all as apply_patches

if __name__ == '__main__':
    apply_patches()
    config = config
    config['debug'] = True
    ok = ok.OK(config)
    ok.start()

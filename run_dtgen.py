import sys
from sebaubuntu_libs.libandroid.device_info import DeviceInfo
from twrpdtgen.main import main as twrpdtgen_main

FALLBACK_PROPS = {
    "ro.build.version.security_patch": "2022-05-05",
    "ro.vendor.build.security_patch": "2022-05-05",
    "ro.product.first_api_level": "29",
    "ro.board.first_api_level": "29",
    "ro.build.version.release": "11",
    "ro.product.device": "RMX2040",
    "ro.product.manufacturer": "realme",
    "ro.product.brand": "realme",
    "ro.product.model": "RMX2040",
}

original_get_first_prop = DeviceInfo.get_first_prop


def patched_get_first_prop(self, props, *args, **kwargs):
    if isinstance(props, str):
        prop_list = [props]
    else:
        prop_list = list(props)

    try:
        return original_get_first_prop(self, props, *args, **kwargs)
    except AssertionError:
        for prop_name in prop_list:
            if prop_name in FALLBACK_PROPS:
                fallback_value = FALLBACK_PROPS[prop_name]
                print(f"[PATCH] Missing {prop_name}; using fallback: {fallback_value}")
                return fallback_value
        print(f"[PATCH] Missing {prop_list[0]}; using empty fallback")
        return ""


def run():
    DeviceInfo.get_first_prop = patched_get_first_prop
    sys.argv = ["twrpdtgen", "recovery.img", "-o", "dt_out"]
    twrpdtgen_main()


if __name__ == "__main__":
    run()
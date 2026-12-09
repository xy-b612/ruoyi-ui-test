import pytest
import time
import os
import re
import allure
from playwright.sync_api import sync_playwright, expect

from config import BASE_URL, HEADLESS
from pages.login_page import LoginPage
from pages.user_page import UserPage
from pages.role_page import RolePage


@pytest.fixture(scope="session")
def browser():
    """整个测试会话前启动一次浏览器"""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        yield browser
        browser.close()


@pytest.fixture(scope="session")
def auth_state(browser):
    """登录一次，保存浏览器状态，供所有已登录用例复用"""
    context = browser.new_context()
    page = context.new_page()
    login = LoginPage(page)
    login.login_with_auto_captcha("admin", "admin123")
    expect(page).to_have_url(re.compile(r".*/index"), timeout=15000)
    state = context.storage_state()
    context.close()
    return state


@pytest.fixture
def page(browser, request):
    """每个用例一个独立页面"""
    context = browser.new_context()
    page = context.new_page()
    # 挂到测试节点上：setup 中途失败时 funcargs 还没有 page，钩子靠这个兜底
    request.node._ui_page = page
    yield page
    context.close()


@pytest.fixture
def logged_in_page(browser, auth_state, request):
    """已登录页面：复用 session 登录态，不再每条用例重新登录"""
    context = browser.new_context(storage_state=auth_state)
    page = context.new_page()
    request.node._ui_page = page
    page.goto(f"{BASE_URL}/index")
    yield page
    context.close()


@pytest.fixture
def user_page(logged_in_page):
    """返回用户管理页对象（已登录）"""
    return UserPage(logged_in_page)


@pytest.fixture
def role_page(logged_in_page):
    """返回角色管理页对象（已登录）"""
    return RolePage(logged_in_page)


@pytest.fixture
def created_user(user_page):
    """创建一个测试用户，用例结束后自动删除"""
    ts = int(time.time() * 1000)
    username = f"test_{ts}"
    nickname = f"测试用户_{ts}"

    # 前置：创建
    user_page.goto()
    user_page.click_add()
    user_page.fill_user_form(nickname, username, "123456")
    user_page.submit()
    user_page.search(username)
    expect(user_page.get_row(username)).to_be_visible(timeout=5000)

    yield username  # ← 把用户名交给用例

    # 后置：清理
    try:
        user_page.search(username)
        row = user_page.get_row(username)
        if row.count() > 0:
            user_page.delete_user(username)
    except Exception as e:
        print(f"[WARN] 清理失败（不影响结果）: {e}")


@pytest.fixture
def created_role(role_page):
    """创建一个测试角色，用例结束后自动删除"""
    temp = int(time.time() * 1000)
    rolename = f"test_{temp}"
    access = f"UItest_{temp}"

    # 前置
    role_page.goto()
    role_page.click_add()
    role_page.fill_role_form(rolename, access)
    role_page.check_menu("系统管理")
    role_page.submit()
    role_page.search(rolename)
    expect(role_page.get_row(rolename)).to_be_visible(timeout=8000)

    info = {"name": rolename, "key": access, "names": [rolename]}

    yield info

    # 后置：清理（改名后旧名、新名都尝试，避免清理不到）
    for name in dict.fromkeys(info.get("names", [info["name"]])):
        try:
            role_page.search(name)
            row = role_page.get_row(name)
            if row.count() > 0:
                role_page.delete_role(name)
        except Exception as e:
            print(f"[WARN] 清理失败（不影响结果） {name}: {e}")


@pytest.fixture
def cleanup_role(role_page):
    """登记本次用例创建的角色，用例结束（无论成败）后清理"""
    names = []

    def register(name):
        names.append(name)

    yield register

    for name in names:
        try:
            role_page.search(name)
            if role_page.get_row(name).count() > 0:
                role_page.delete_role(name)
        except Exception as e:
            print(f"[WARN] 角色清理失败 {name}: {e}")


@pytest.fixture
def cleanup_user(user_page):
    """登记本次用例创建的用户，用例结束（无论成败）后清理"""
    names = []

    def register(name):
        names.append(name)

    yield register

    for name in names:
        try:
            user_page.search(name)
            if user_page.get_row(name).count() > 0:
                user_page.delete_user(name)
        except Exception as e:
            print(f"[WARN] 用户清理失败 {name}: {e}")


def _get_page(item):
    """从用例参数里找可用的 page：先直接取，再从页面对象里取"""
    page = getattr(item, "_ui_page", None)
    if page is not None:
        return page

    funcargs = item.funcargs
    for key in ("page", "logged_in_page"):
        obj = funcargs.get(key)
        if obj is not None:
            return obj
    for key in ("user_page", "role_page"):
        obj = funcargs.get(key)
        page = getattr(obj, "page", None)
        if page is not None:
            return page
    return None


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)

    # 任意阶段失败都尝试截图（setup 失败在 UI 自动化中很常见）
    if not rep.failed:
        return
    if getattr(item, "_screenshot_done", False):
        return

    page = _get_page(item)
    if page is None or page.is_closed():
        print(f"\n[WARN] {rep.when} 阶段失败，但拿不到可用页面，无法截图")
        return

    os.makedirs("reports", exist_ok=True)
    img_path = f"reports/fail_{item.name}.png"
    try:
        shot = page.screenshot(full_page=True)
        with open(img_path, "wb") as f:
            f.write(shot)
        allure.attach(shot, name=f"失败截图（{rep.when} 阶段）",
                      attachment_type=allure.attachment_type.PNG)
        item._screenshot_done = True
        print(f"\n[SCREENSHOT] 失败截图已保存: {img_path}（阶段：{rep.when}）")
    except Exception as e:
        print(f"\n[WARN] 截图捕获异常: {e}")

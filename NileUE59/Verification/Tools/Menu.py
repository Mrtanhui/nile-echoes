"""Run inside the editor to add a Tools > Nile Echoes menu for this session only."""
from pathlib import Path
import unreal as u
import runpy

TOOLS=Path(__file__).resolve().parent
OWNER='NileWorkshopMenu'
ROOT='LevelEditor.MainMenu.Tools'
ACTIONS=(
  ('NileModern','切换关卡','现代 · 商业街与照相馆','先保存其他改动，再载入现代场景'),
  ('NileAncient','切换关卡','古代 · 码头与工坊','先保存其他改动，再载入古代场景'),
  ('View1_street','现代机位','商业街 · 卡里姆','切到日光和原商业街机位'),
  ('View2_hero','现代机位','近景 · 玛雅','切到日光和人物近景机位'),
  ('View3_night','现代机位','照相馆 · 努尔','切到夜景和照相馆街口机位'),
  ('View4_river','古代机位','栈桥与船桨','切到白天的码头'),
  ('View5_market','古代机位','摊贩与作坊','切到白天的集市'),
  ('View6_dusk','古代机位','尼罗河的落日','沿河望向吉萨'),
  ('View7_sphinx','古代机位','狮身人面像 · 正面','取景于神庙门楣上方。相机调整可撤销。'),
  ('Day','光线','日光','更新太阳、光照、天幕和曝光'),
  ('GoldenHour','光线','黄昏','更新太阳、光照、天幕和曝光'),
  ('Night','光线','月夜','更新月亮、光照、天幕和曝光'),
  ('ReadGame','陈设','读入开发版位移','仅在当前关卡的可回传陈设都位于初始位置时读入。可撤销。'),
  ('offsets','陈设','导出当前时代位移','将位置合并到 Verification/Export/Workshop.json，开发工程保持原样')
)
def command(action):
    if action not in {a[0] for a in ACTIONS}:raise ValueError(action)
    if action in ('NileModern','NileAncient'):
        world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        dest='/Game/NileWorkshop/Maps/'+action
        if world.get_path_name().split('.')[0]==dest:return
        if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
            raise RuntimeError('有未保存的关卡。请先保存，或通过编辑器的文件菜单切换关卡。')
        if not u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(dest):
            raise RuntimeError('没有找到关卡 '+dest)
    else:
        runpy.run_path(str(TOOLS/(action+'.py')),run_name='__main__')

def dispatch(action):
    try:
        command(action)
        if action=='offsets' and hasattr(u,'EditorDialog'):
            u.EditorDialog.show_message('尼罗河回声','已合并两个时代的位移文件。\n'+str(TOOLS.parent/'Export/Workshop.json')+'\n请先复核，再在终端执行 ApplyToGame.py。',u.AppMsgType.OK)
    except (ValueError,RuntimeError,OSError) as err:
        u.log_warning('尼罗河回声 · '+str(err))
        if hasattr(u,'EditorDialog'):
            u.EditorDialog.show_message('尼罗河回声',str(err),u.AppMsgType.OK)
        else:raise

def menu_source(action):
    if action not in {a[0] for a in ACTIONS}:raise ValueError(action)
    return '__import__("runpy").run_path('+repr(str(TOOLS/'Menu.py'))+')["dispatch"]('+repr(action)+')'

def install():
    hub=u.ToolMenus.get()
    hub.unregister_owner_by_name(OWNER)
    top=hub.extend_menu(ROOT)
    menu=top.add_sub_menu(OWNER,'NileWorkshop',OWNER,'尼罗河回声','调整工作坊中的场景、光线与陈设')
    for name,section,label,tip in ACTIONS:
        entry=u.ToolMenuEntry(name=OWNER+'_'+name,type=u.MultiBlockType.MENU_ENTRY)
        entry.set_label(label)
        entry.set_tool_tip(tip)
        src=menu_source(name)
        entry.set_string_command(u.ToolMenuStringCommandType.PYTHON,'',src)
        menu.add_menu_entry(section,entry)
    hub.refresh_all_widgets()
    u.log('已添加菜单「工具 → 尼罗河回声」')
    return len(ACTIONS)
if __name__=='__main__':install()

# One-time Epic sign-in for MetaHuman's cloud (the face rig and the texture sources). Run by `tools\unreal.ps1 -HeroSignIn`,
# in the editor WITH a window: Epic's login page opens in the browser, and if the MetaHuman licence has not been accepted
# on this account the editor shows it first. Nez signs in (and reads and accepts the licence) there; the sign-in is kept
# on this PC afterwards, so every later run (`-Hero`) works with no window.
import unreal

sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
ch = tools.create_asset(asset_name='MHC_SignInTest', package_path='/Game/Characters/Scratch',
                        asset_class=unreal.MetaHumanCharacter,
                        factory=unreal.new_object(type=unreal.MetaHumanCharacterFactoryNew))
sub.try_add_object_to_edit(ch)
rp = unreal.MetaHumanCharacterAutoRiggingRequestParams()
rp.blocking, rp.report_progress = True, True
rp.rig_type = unreal.MetaHumanRigType.JOINTS_ONLY
sub.request_auto_rigging(ch, rp)
unreal.log('HERO signin request finished (a LogMetaHumanAuth "Login failed" line above means it did not work)')
sub.remove_object_to_edit(ch)
unreal.SystemLibrary.quit_editor()

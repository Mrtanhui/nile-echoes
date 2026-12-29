"""Switch lighting in an existing Nile Workshop map. Executed in UE editor Python."""
import unreal as u
ROOT='/Game/NileWorkshop'
# Source light vectors and the 3 authored Cycles hemispheres follow the orientation of the game.
SUN=[(.63,.474,.71),(-.946,.289,.17),(-.42,.59,.415)]
POWER=[6.1,6.7,.81]
SKY=[.55,.62,1.07]
TINT=[(1,.919,.795),(1,.462,.195),(.454,.64,1)]
HAZE=[(1.29,1.28,1.15),(1.29,.723,.488),(.069,.089,.159)]
EXPOSURE=[-.18,.07,1.31]
HORIZON=[.019,.023,.009]
def color(c):return u.LinearColor(c[0],c[1],c[2],1.)
def target_rotation(vector):
    return u.MathLibrary.make_rot_from_x(u.Vector(*vector))
def apply(day,actors=None):
    if day not in (0,1,2):raise ValueError('未知时段')
    if actors is None:
        world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        if world.get_path_name().split('.')[0] not in (ROOT+'/Maps/NileModern',ROOT+'/Maps/NileAncient'):
            raise ValueError('请先在编辑器中打开 NileModern 或 NileAncient')
        actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    lights=[a for a in actors if any(str(t).startswith('NileLight_') for t in a.get_editor_property('tags'))]
    components={'Dome':u.StaticMeshComponent,'Sun':u.DirectionalLightComponent,'Fill':u.DirectionalLightComponent,'Fog':u.ExponentialHeightFogComponent,'Sky':u.SkyLightComponent,'Point':u.LocalLightComponent}
    changed={}
    for ob in lights:
        ob.modify()
        tag=next(str(t) for t in ob.get_editor_property('tags') if str(t).startswith('NileLight_'))
        group=tag.split('_')[1]
        changed[group]=changed.get(group,0)+1
        c=ob.get_component_by_class(components[group]) if group in components else None
        if c:c.modify()
        if group=='Dome':
            mat=u.load_asset(ROOT+'/Materials/M_West'+str(day));assert mat
            c.set_material(0,mat)
        elif group=='Sun':
            x,y,z=SUN[day]
            ob.set_actor_rotation(target_rotation((-x,y,-z)),False)
            c.set_intensity(POWER[day]);c.set_light_color(color(TINT[day]))
        elif group=='Fill':
            c.set_intensity((.39,.27,.084)[day]);c.set_light_color(color(((.88,.969,1),(.686,.76,1),(.386,.555,1))[day]))
        elif group=='Fog':
            c.set_fog_density(HORIZON[day]);c.set_fog_inscattering_color(color(HAZE[day]))
            c.set_directional_inscattering_color(color(tuple(.35*f for f in TINT[day])))
        elif group=='Sky':
            c.set_intensity(SKY[day])
            c.set_lower_hemisphere_color(color(((.25,.184,.11),(.28,.137,.08),(.014,.012,.021))[day]))
        elif group=='View':
            settings=ob.get_editor_property('settings')
            for k,val in [('auto_exposure_method',u.AutoExposureMethod.AEM_MANUAL),('auto_exposure_bias',EXPOSURE[day]),('auto_exposure_apply_physical_camera_exposure',False),('motion_blur_amount',0.),('vignette_intensity',.16),('bloom_intensity',.22),('ambient_occlusion_intensity',.93),('ambient_occlusion_radius',58.)]:
                settings.set_editor_property('override_'+k,True)
                settings.set_editor_property(k,val)
            ob.set_editor_property('settings',settings)
        elif group=='Point':
            val=float(tag.split('_')[2+day])
            c.set_intensity(val*(1.,.85,.61)[day])
    for ob in actors:
        if not any(str(tag).startswith('NileGeometry_') for tag in ob.get_editor_property('tags')):continue
        c=ob.get_component_by_class(u.StaticMeshComponent)
        if not c:continue
        m=c.get_material(0)
        if not m:continue
        if m.get_name()=='M_NileWater' or (c.get_num_materials()>1 and c.get_material(1).get_name()=='M_NileGlass'):
            c.modify()
            c.set_default_custom_primitive_data_float(0,float(day))
            c.set_custom_primitive_data_float(0,float(day))
            changed['Reflection']=changed.get('Reflection',0)+1
    for ob in lights:
        if 'NileLight_Sky' in [str(t) for t in ob.get_editor_property('tags')]:
            ob.get_component_by_class(u.SkyLightComponent).recapture_sky()
    assert all(changed.get(k)==1 for k in ['Sun','Dome','Sky','Fog','View','Fill']),changed
    u.log('NILE_WORKSHOP LIGHTS '+str(day)+' '+str(changed))
    return changed

if __name__=='__main__':
    with u.ScopedEditorTransaction('尼罗河回声 · 切换灯光'):
        apply(int(globals().get('NILE_TIME',0)))

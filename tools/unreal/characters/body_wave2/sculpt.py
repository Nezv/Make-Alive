"""Wave 2 displacement fields in millimetres in the Dice neutral pose, facing -Y."""
import numpy as np


def ramp(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def g(t, r):
    return np.exp(-.5*(t/r)**2)


def sculpt(tag, src):
    female, undead = tag == 'Female', tag == 'Zombie'
    p = src['rest_plain'].astype(float)*1000
    x, y, z = p.T
    ax, side = abs(x), np.sign(x)
    # One field across UV islands, including both sides of the neckline.
    q = p.copy()
    dx, dy, dz = q.T
    eye_z = 1593 if female else 1686
    eye_x = 30 if female else 32.5
    eye = z-eye_z
    front = ramp(-38, -80, y)
    mask = front*ramp(38, 21, eye)*ramp(-154, -112, eye)
    orbit = g(ax-eye_x, 17)*g(eye, 12)*front*ramp(0,14,ax)
    nose = g(x, 12)*g(eye+38, 18)*front
    cheek = g(ax-40, 16)*g(eye+33, 17)*front
    jaw = g(eye+87, 29)*ramp(-8, -57, y)
    mouth = g(x, 24)*g(eye+70, 13)*front
    if not undead:
        # Eye globe, lid and tear line travel together. Fall off before hair roots.
        dx += side*(ax-eye_x)*orbit*(.23 if female else .105)
        dz += (eye+.6)*orbit*(.36 if female else .13)
        dy -= orbit*(1.2 if female else .55)
        dx -= x*nose*(.105 if female else .035)
        dy += nose*(3.0 if female else 1.6)
        if female:
            dx -= x*.075*jaw + x*.052*mouth
            dy -= 2.8*cheek + 1.2*mouth
            dz += 5.0*jaw*mask + 1.6*g(ax-21, 6)*g(eye+69, 8)*front
            dz += 1.6*side*(x-side*eye_x)/15*orbit
        else:
            dx += x*.071*jaw
            dy -= 3.5*g(ax-28, 18)*g(eye-13, 7)*front + 2.2*cheek
            dy -= 2.8*g(x, 19)*g(eye+106, 12)*front
            dz -= 2*g(ax-15, 12)*g(eye-12, 8)*front
    # Deltoids, biceps and forearms expand about the joint axes.
    joints = dict(zip(src['bone_names'], src['heads_plain']*1000))
    pts = np.column_stack([ax,y,z])
    for j, k, peak, gain, radius in [
            ('upperarm_l', 'lowerarm_l', .13, -.045 if female else .197, 110),
            ('upperarm_l', 'lowerarm_l', .61, -.07 if female else .155, 86),
            ('lowerarm_l', 'hand_l', .32, -.055 if female else .135, 82),
            ('thigh_l', 'calf_l', .41, -.044 if female else .062, 125),
            ('calf_l', 'foot_l', .38, -.068 if female else .036, 95)]:
        a = joints[j]
        d = joints[k]-a
        t = ((pts-a)@d)/(d@d)
        v = pts-(a+t[:,None]*d)
        w = ramp(radius, radius*.74, np.linalg.norm(v,axis=1))*g(t-peak,.21)
        w *= ramp(0, 61, ax)*ramp(-.30, .04,t)*ramp(1.06,.87,t)
        if undead:
            gain = -.085 if j.startswith(('upper','lower')) else -.055
        q += v*np.column_stack((side,np.ones_like(x),np.ones_like(x)))*(gain*w[:,None])
    torso = ramp(231,153,ax)*ramp(750,930,z)*ramp(1470,1390,z)
    if female:
        taper = (.094*g(z-1095,95) + .043*g(z-960,49) - .011*g(z-847,68))*torso
        dx -= x*taper
        dy -= (y+26)*(.064*g(z-1002,90)+.035*g(z-1100,120))*torso
        dy -= 5.5*g(ax-68,49)*g(z-1237,42)*front
        # Softer, more tapered outer thigh.
        dx -= side*5*g(z-700,137)*ramp(103,153,ax)*ramp(220,185,ax)
    elif not undead:
        # Broad shoulder shelf, flat planes at the pec edge and waist.
        dx += x*(.118*g(z-1324,88)-.118*g(z-1076,115))*torso
        dy -= (y+25)*.155*g(z-1058,100)*torso
        pec = (1-.73*g(x,19))*g(ax-73,64)*g(z-1346,49)
        crease = g(z-1290-.0019*(ax-48)**2,12)*g(ax-70,67)
        ridge = g(z-1193,104)*g(ax-40,29)
        abs_line = sum(g(z-h+.0015*ax**2,9) for h in [1105,1166,1226])
        dy -= torso*front*(23*pec-5*crease+ridge*(10-7*abs_line)-1.5*g(x,12)*g(z-1230,125))
        dy += torso*ramp(40,100,y)*11*g(ax-83,48)*g(z-1340,84)
    else:
        # P037 has a second bind pose with the long finger and arm chains.
        # Keep the eyelids attached to the globes. Suppress the old lip fold
        # discontinuity at the edge of the mouth by smoothing the jaw field.
        gaunt = src['gaunt'].astype(float)*1000
        gaunt *= (1-.98*g(eye,16)*front)[:,None]
        q += (src['rest']-src['rest_plain'])*1000 + gaunt*.90
        dx -= side*4.3*cheek*ramp(0,22,ax)
        dy += 6*cheek + 3.5*orbit
        dy -= 8*g(ax-26,21)*g(eye-12-.28*(ax-27),8)*front
        dz -= 4.8*g(ax-16,12)*g(eye-9,10)*front
        dy += 6*nose
        dx += side*4.2*g(eye+5,22)*ramp(66,83,ax)*ramp(-51,-8,y)
        dz += 13*g(eye-3,16)*ramp(68,85,ax)*ramp(-51,-8,y)
        dx += side*3.6*g(ax-29,11)*g(eye+67,16)*front
        # Draw in the flanks. Raised diagonal bands below the clavicles.
        dx -= x*.09*g(z-1090,95)*torso
        dy -= 7.2*g(z-1413-.26*ax,11)*front*torso*ramp(0,35,ax)
        dy += 5.5*g(z-1380-.23*ax,14)*front*torso
        q += src['teeth']*1170
        # The mouth bag and both dental arches need independent clearance.
        # In particular the cheek hollow must not drag the maxilla forward.
        inside = np.zeros(len(p),bool)
        inside[32460:33040] = inside[44561:48341] = True
        upper = inside & (src['jaw_weight']<.5)
        dy[upper] += 8.5
        skin = slice(33040,44561)
        dy[skin] -= (g(ax-16,11)*g(eye+57,10)*front*4.5)[skin]
    return q/1000


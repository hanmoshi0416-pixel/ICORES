"""Portable native-ARM solver for the allocation and reference CBC APIs."""
import platform
import pulp

def make_solver(*,msg=False,timeLimit=None,threads=2,gapRel=None,**kwargs):
    if platform.system()=='Darwin' and platform.machine()=='arm64':
        import highspy
        highspy.Highs.resetGlobalScheduler(True)
        return pulp.HiGHS(msg=msg,timeLimit=timeLimit,threads=threads,gapRel=gapRel)
    return pulp.PULP_CBC_CMD(msg=msg,timeLimit=timeLimit,threads=threads,gapRel=gapRel,**kwargs)

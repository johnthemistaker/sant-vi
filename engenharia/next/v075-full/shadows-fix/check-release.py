from install import *
check_shaders(target/'release/shader-replace')
print('Commit',git('rev-parse','HEAD'))
idle()

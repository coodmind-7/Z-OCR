import paddle

# Check if fused_rms_norm is available (non-ext version)
try:
    from paddle.incubate.nn.functional import fused_rms_norm
    print('fused_rms_norm available')
except Exception as e:
    print(f'fused_rms_norm NOT available: {e}')

try:
    from paddle.incubate.nn.functional import fused_rms_norm_ext
    print('fused_rms_norm_ext available')
except Exception as e:
    print(f'fused_rms_norm_ext NOT available: {e}')

# Check current paddle version and build
print(f'\nPaddle: {paddle.__version__}')
print(f'CUDA: {paddle.version.cuda()}')

# Check if we can see registered kernels
try:
    from paddle.phi.core import KernelFactory
    print('KernelFactory accessible')
except Exception as e:
    print(f'KernelFactory NOT accessible: {e}')

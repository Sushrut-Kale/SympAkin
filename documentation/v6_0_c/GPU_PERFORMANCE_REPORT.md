# Hardware vs Software WebGL Performance Report (V6.0-C)

## Hardware Renderer: `ANGLE (NVIDIA, Vulkan 1.4.341 (NVIDIA NVIDIA GeForce RTX 5050 Laptop GPU (0x00002DD8)), NVIDIA)`
| Tier | Doctor FPS | Doctor Tris | Anatomy Surface FPS | Anatomy Tris | Combined FPS | Combined Tris | Surface+Skeletal FPS (Tris) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HIGH | 54.1 | 119858 | 60 | 53562 | 59.4 | 173420 | 60 (232970) |
| BALANCED | 57.4 | 91296 | 60 | 31206 | 59.3 | 122502 | — |
| LOW | 46.4 | 33134 | 60 | 5691 | 60 | 38825 | — |

## Software Renderer: `ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)`
| Tier | Doctor FPS | Doctor Tris | Anatomy Surface FPS | Anatomy Tris | Combined FPS | Combined Tris | Surface+Skeletal FPS (Tris) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HIGH | 10 | 119858 | 39 | 53562 | 9.8 | 173420 | 14 (232970) |
| BALANCED | 11.3 | 91296 | 42 | 31206 | 12.3 | 122502 | — |
| LOW | 2.3 | 33134 | 28 | 5691 | 3.2 | 38825 | — |

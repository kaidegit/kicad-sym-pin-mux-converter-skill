---
name: kicad-sym-pin-mux-converter
description: 转换 KiCad 符号库 (.kicad_sym) 的引脚复用格式。将 HPM 风格（所有复用功能用 '/' 连接写在 name 中）转换为 STM32H7 风格（主名称 + alternate 关键字）。
---

# KiCad Symbol Pin Multiplexer Converter

将 KiCad 符号库文件中引脚的复用表示方式从 HPM 风格转换为 STM32H7 风格。

## 背景

KiCad 符号库支持用 `alternate` 关键字声明引脚的复用功能（Alternate Pin Functions），
这在原理图设计时非常有用，可以让引脚显示不同的功能名称。

### 两种格式的对比

**HPM 风格（旧格式）**：所有功能用 `/` 连接，全部写在 `name` 属性中

```lisp
(pin bidirectional line (at -5.08 -21.59 0) (length 5.08)
    (name "PZ03/UART4.RXD/I2C2.SDA/BGPIO_Z03/WBUTN/TAMP03/SOC_PZ03"
        (effects (font (size 1.27 1.27))))
    (number "L4" (effects (font (size 1.27 1.27)))))
```

**STM32H7 风格（新格式）**：主名称保留，其余功能用 `alternate` 声明

```lisp
(pin bidirectional line
    (at -5.08 -21.59 0)
    (length 5.08)
    (name "PZ03"
        (effects
            (font
                (size 1.27 1.27)
            )
        )
    )
    (number "L4"
        (effects
            (font
                (size 1.27 1.27)
            )
        )
    )
    (alternate "UART4.RXD" bidirectional line)
    (alternate "I2C2.SDA" bidirectional line)
    (alternate "BGPIO_Z03" bidirectional line)
    (alternate "WBUTN" bidirectional line)
    (alternate "TAMP03" bidirectional line)
    (alternate "SOC_PZ03" bidirectional line)
)
```

## 使用场景

1. 将 HPM 系列 MCU 的 KiCad 符号库转换为标准 alternate 格式
2. 处理其他厂商的符号库，如果它们也把复用功能用 `/` 连接在 name 中
3. 批量转换旧的 KiCad v7 紧凑格式为新版本的多行缩进格式

## 使用方法

### 命令行直接执行

```bash
# 基本用法：覆盖原文件
python3 /Users/kai/.agents/skills/kicad-sym-pin-mux-converter/convert_pins.py \
    /path/to/input.kicad_sym

# 指定输出文件
python3 /Users/kai/.agents/skills/kicad-sym-pin-mux-converter/convert_pins.py \
    /path/to/input.kicad_sym /path/to/output.kicad_sym

# 自动创建备份
python3 /Users/kai/.agents/skills/kicad-sym-pin-mux-converter/convert_pins.py \
    --backup /path/to/input.kicad_sym
```

### 作为 Python 模块导入

```python
from convert_pins import convert_file

stats = convert_file('input.kicad_sym', 'output.kicad_sym')
print(f"处理了 {stats['modified_pins']} 个引脚")
print(f"生成了 {stats['total_alternates']} 个 alternate 条目")
```

## 转换规则

| 规则 | 说明 |
|------|------|
| **提取主名称** | `name` 中用 `/` 分隔的第一个字段作为主名称 |
| **生成 alternate** | 其余字段各生成一个 `(alternate "功能名" <方向> <类型>)` |
| **继承方向类型** | alternate 默认继承主 pin 的方向和类型 |
| **展开格式** | 将单行紧凑格式展开为标准多行缩进格式 |
| **无复用的引脚** | 不含 `/` 的引脚只展开格式，不生成 alternate |

## 支持的输入格式

- KiCad v7 紧凑单行格式 `(version 20220914)`
- pin 块必须严格为 4 行：`(pin ...) (name ...) (number ...) )`
- name 中用 `/` 分隔复用功能

## 转换示例

### 转换前
```lisp
(pin bidirectional line (at -5.08 -16.51 0) (length 5.08)
    (name "PY01/PGPIO_Y01/JTAG.TDI/PTMR.CAPT0/SOC_PY01" (effects (font (size 1.27 1.27))))
    (number "M4" (effects (font (size 1.27 1.27)))))
```

### 转换后
```lisp
(pin bidirectional line
    (at -5.08 -16.51 0)
    (length 5.08)
    (name "PY01"
        (effects
            (font
                (size 1.27 1.27)
            )
        )
    )
    (number "M4"
        (effects
            (font
                (size 1.27 1.27)
            )
        )
    )
    (alternate "PGPIO_Y01" bidirectional line)
    (alternate "JTAG.TDI" bidirectional line)
    (alternate "PTMR.CAPT0" bidirectional line)
    (alternate "SOC_PY01" bidirectional line)
)
```

## 注意事项

- 转换前建议用 `--backup` 创建备份
- 脚本只处理符合 HPM 紧凑格式的 pin 定义（4 行一块）
- 已经转换过的文件（含 alternate 关键字）不会被重复处理
- 转换后文件体积会增大（格式展开导致），属正常现象

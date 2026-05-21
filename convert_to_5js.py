#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
题库转换工具 v3 - 将TXT题库转换为5个独立的JavaScript文件
改进v3：逐行扫描+智能拆分一行中的多个题目，处理所有边界情况
使用方法: python convert_to_5js.py
"""

import json
import re
from datetime import datetime


def split_multi_content_line(line):
    """
    将包含多个题目内容的行拆分成多个片段
    例如: 'D.第一个结合 7.习近平总结...（D）的基础上...'
    拆分为: ['D.第一个结合', '7.习近平总结...（D）的基础上...']
    
    注意：只拆分选项文本后面紧跟新题号的情况，不拆分选项内容中的数字
    """
    parts = []
    
    # 使用正则匹配：新题目 = 空格 + 数字 + 点，且数字不在选项字母之后紧邻
    # 模式：找到 " 数字." 但前面不是 A-F 字母（即不是选项的一部分）
    pattern = r'(?<![A-F])(\s+\d+\.)'
    
    # 找到所有新题目的起始位置
    split_positions = []
    for match in re.finditer(r'(\d+)\.', line):
        start = match.start()
        num = match.group(1)
        
        # 只处理合理范围的题号（1-500）
        if not num.isdigit():
            continue
        num_val = int(num)
        if num_val < 1 or num_val > 500:
            continue
        
        # 检查前面字符：如果是字母（选项），不拆分
        if start > 0 and line[start - 1].isalpha():
            continue
        
        # 检查更前面：如果是选项模式（A. xxx 10.），不拆分
        # 看 start 前面是否有 "X." 模式
        if start >= 2:
            prefix = line[max(0, start-3):start]
            # 如果前面是 "A. " 或类似模式，可能是选项内容中的数字
            if re.match(r'[A-D][\.、]\s*$', prefix):
                continue
        
        split_positions.append(start)
    
    if not split_positions:
        return None
    
    # 按找到的位置拆分
    prev_pos = 0
    for pos in split_positions:
        part = line[prev_pos:pos].strip()
        if part:
            parts.append(part)
        prev_pos = pos
    
    # 最后一部分
    last_part = line[prev_pos:].strip()
    if last_part:
        parts.append(last_part)
    
    return parts if len(parts) > 1 else None


def clean_text(text):
    """清理文本中的多余空格和换行痕迹"""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_options_from_text(text, max_letter='D'):
    """从文本中提取选项，返回 (题干部分, 选项列表)
    
    支持多种选项格式：
    - A.xxx 或 A、xxx（标准格式）
    - A．xxx（全角点）
    - A xxx（空格分隔）
    """
    options = []
    # 匹配多种分隔符：. 、 ． 或空格
    sep = r'[\.、．\s]'
    pattern = rf'([{chr(ord("A"))}-{max_letter}]){sep}+(.+?)(?=\s+[{chr(ord("A"))}-{max_letter}]{sep}+|$)'
    
    matches = list(re.finditer(pattern, text))
    if not matches:
        return text, []
    
    # 选项之前的部分是题干
    first_opt_start = matches[0].start()
    question_part = text[:first_opt_start].strip()
    
    for match in matches:
        letter = match.group(1)
        opt_text = match.group(2).strip()
        options.append(f"{letter}.{opt_text}")
    
    return question_part, options


def parse_single_choice(text):
    """解析单选题"""
    lines = text.split('\n')
    questions = []
    current_chapter = '其他'
    
    # 先将所有行展平为一个列表，处理一行多题的情况
    flat_items = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        
        parts = split_multi_content_line(stripped)
        if parts:
            flat_items.extend(parts)
        else:
            flat_items.append(stripped)
    
    # 现在逐条处理
    i = 0
    while i < len(flat_items):
        item = flat_items[i]
        
        # 检测章节标题
        if item.startswith('《') and '》' in item:
            current_chapter = item
            i += 1
            continue
        
        # 检测题目行
        num_match = re.match(r'^(\d+)\.(.+)$', item)
        if not num_match:
            i += 1
            continue
        
        question_number = int(num_match.group(1))
        question_rest = num_match.group(2).strip()
        
        # 合并后续非题目行到题干（处理跨行题干）
        while i + 1 < len(flat_items):
            next_item = flat_items[i + 1]
            # 如果下一行是选项或新题目，停止合并
            if re.match(r'^[A-D][\.、]', next_item):
                break
            if re.match(r'^\d+\.', next_item):
                break
            if next_item.startswith('《') and '》' in next_item:
                break
            # 否则合并到题干
            question_rest = question_rest + ' ' + next_item
            i += 1
        
        # 提取答案（支持括号中有空格，如 "（C ）"）
        answer_match = re.search(r'[（\(]\s*([A-D])\s*[）\)]', question_rest)
        if not answer_match:
            i += 1
            continue
        
        answer = answer_match.group(1)
        
        question_text = re.sub(r'[（\(]\s*[A-D]\s*[）\)]', '______', question_rest)
        question_text = clean_text(question_text)
        
        # 收集选项
        options = []
        j = i + 1
        
        # 先检查题干所在行是否包含选项（如 "Q text A.opt1 B.opt2"）
        _, inline_opts = extract_options_from_text(question_rest)
        if inline_opts:
            for opt in inline_opts:
                opt_letter = opt[0]
                if opt_letter not in [o[0] for o in options]:
                    options.append(opt)
        
        # 也检查用空格代替点的选项（如 "A xxx" "B yyy"）
        space_opt_pattern = r'(?<![A-Z])\s([A-D])\s+([^\sA-Z][^A-Z]*?)(?=\s+[A-D]\s+|$)'
        space_opts = re.findall(space_opt_pattern, question_rest)
        for opt_letter, opt_text in space_opts:
            if opt_letter not in [o[0] for o in options]:
                options.append(f"{opt_letter}.{opt_text.strip()}")
        
        while j < len(flat_items) and len(options) < 4:
            opt_item = flat_items[j]
            
            if re.match(r'^\d+\.', opt_item):
                break
            if opt_item.startswith('《') and '》' in opt_item:
                break
            
            # 尝试提取一行中的多个选项
            _, extracted_opts = extract_options_from_text(opt_item)
            if extracted_opts:
                for opt_letter, opt_text in [(o[0], o[2:]) for o in extracted_opts]:
                    if opt_letter not in [o[0] for o in options]:
                        options.append(f"{opt_letter}.{opt_text}")
                j += 1
            else:
                # 也尝试简单的单选项匹配
                opt_match = re.match(r'^([A-D])[\.、]\s*(.+)$', opt_item)
                if opt_match:
                    letter = opt_match.group(1)
                    opt_text = opt_match.group(2).strip()
                    # 检查 opt_text 中是否还包含其他选项
                    inner_opts = re.findall(r'([A-D])[\.、]\s*(.+?)(?=\s+[A-D][\.、]|$)', opt_text)
                    if inner_opts:
                        # 第一个选项用匹配到的文本，后续选项分开
                        first_text = opt_text[:opt_text.find(inner_opts[0][0])-1].strip()
                        # 找到第一个内嵌选项的位置
                        first_inner_match = re.search(r'\s+[A-D][\.、]', opt_text)
                        if first_inner_match:
                            first_text = opt_text[:first_inner_match.start()].strip()
                        options.append(f"{letter}.{first_text}")
                        for il, it in inner_opts:
                            if il not in [o[0] for o in options]:
                                options.append(f"{il}.{it.strip()}")
                    else:
                        options.append(f"{letter}.{opt_text}")
                    j += 1
                else:
                    j += 1
        
        # 去重选项
        seen_letters = set()
        unique_options = []
        for opt in options:
            letter = opt[0]
            if letter not in seen_letters:
                seen_letters.add(letter)
                unique_options.append(opt)
        options = unique_options
        
        if len(options) == 4:
            questions.append({
                'type': 'single',
                'number': question_number,
                'question': question_text,
                'options': options,
                'answer': answer,
                'chapter': current_chapter
            })
        
        i += 1
    
    return questions


def parse_multiple_choice(text):
    """解析多选题"""
    lines = text.split('\n')
    questions = []
    current_chapter = '其他'
    
    flat_items = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        parts = split_multi_content_line(stripped)
        if parts:
            flat_items.extend(parts)
        else:
            flat_items.append(stripped)
    
    i = 0
    while i < len(flat_items):
        item = flat_items[i]
        
        if item.startswith('《') and '》' in item:
            current_chapter = item
            i += 1
            continue
        
        num_match = re.match(r'^(\d+)\.(.+)$', item)
        if not num_match:
            i += 1
            continue
        
        question_number = int(num_match.group(1))
        question_rest = num_match.group(2).strip()
        
        while i + 1 < len(flat_items):
            next_item = flat_items[i + 1]
            if re.match(r'^[A-F][\.、]', next_item):
                break
            if re.match(r'^\d+\.', next_item):
                break
            if next_item.startswith('《') and '》' in next_item:
                break
            question_rest = question_rest + ' ' + next_item
            i += 1
        
        answer_match = re.search(r'[（\(]\s*([A-Z]{2,})\s*[）\)]', question_rest)
        if not answer_match:
            i += 1
            continue
        
        answer = answer_match.group(1)
        question_text = re.sub(r'[（\(]\s*[A-Z]{2,}\s*[）\)]', '______', question_rest)
        question_text = clean_text(question_text)
        
        options = []
        j = i + 1
        
        while j < len(flat_items) and len(options) < 6:
            opt_item = flat_items[j]
            if re.match(r'^\d+\.', opt_item):
                break
            if opt_item.startswith('《') and '》' in opt_item:
                break
            
            _, extracted_opts = extract_options_from_text(opt_item, max_letter='F')
            if extracted_opts:
                for opt_letter, opt_text in [(o[0], o[2:]) for o in extracted_opts]:
                    if opt_letter not in [o[0] for o in options]:
                        options.append(f"{opt_letter}.{opt_text}")
                j += 1
            else:
                opt_match = re.match(r'^([A-F])[\.、]\s*(.+)$', opt_item)
                if opt_match:
                    letter = opt_match.group(1)
                    opt_text = opt_match.group(2).strip()
                    inner_opts = re.findall(r'([A-F])[\.、]\s*(.+?)(?=\s+[A-F][\.、]|$)', opt_text)
                    if inner_opts:
                        first_inner_match = re.search(r'\s+[A-F][\.、]', opt_text)
                        if first_inner_match:
                            first_text = opt_text[:first_inner_match.start()].strip()
                        else:
                            first_text = opt_text
                        options.append(f"{letter}.{first_text}")
                        for il, it in inner_opts:
                            if il not in [o[0] for o in options]:
                                options.append(f"{il}.{it.strip()}")
                    else:
                        options.append(f"{letter}.{opt_text}")
                    j += 1
                else:
                    j += 1
        
        seen_letters = set()
        unique_options = []
        for opt in options:
            letter = opt[0]
            if letter not in seen_letters:
                seen_letters.add(letter)
                unique_options.append(opt)
        options = unique_options
        
        if len(options) >= 4:
            questions.append({
                'type': 'multiple',
                'number': question_number,
                'question': question_text,
                'options': options,
                'answer': answer,
                'chapter': current_chapter
            })
        
        i += 1
    
    return questions


def parse_judge(text):
    """解析判断题"""
    lines = text.split('\n')
    questions = []
    current_chapter = '其他'
    
    flat_items = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        parts = split_multi_content_line(stripped)
        if parts:
            flat_items.extend(parts)
        else:
            flat_items.append(stripped)
    
    i = 0
    while i < len(flat_items):
        item = flat_items[i]
        
        if item.startswith('《') and '》' in item:
            current_chapter = item
            i += 1
            continue
        
        num_match = re.match(r'^(\d+)\.(.+)$', item)
        if not num_match:
            i += 1
            continue
        
        question_number = int(num_match.group(1))
        question_rest = num_match.group(2).strip()
        
        # 合并后续行（包括答案行）
        while i + 1 < len(flat_items):
            next_item = flat_items[i + 1]
            if re.match(r'^\d+\.', next_item):
                break
            if next_item.startswith('《') and '》' in next_item:
                break
            question_rest = question_rest + ' ' + next_item
            i += 1
        
        answer_match = re.search(r'[（\(]([×√✓✗])[）\)]', question_rest)
        if answer_match:
            answer = answer_match.group(1)
            question_text = re.sub(r'\s*[（\(][×√✓✗][）\)]', '（  ）', question_rest)
            question_text = clean_text(question_text)
            
            questions.append({
                'type': 'judge',
                'number': question_number,
                'question': question_text,
                'answer': answer,
                'chapter': current_chapter
            })
        
        i += 1
    
    return questions


def parse_short_answer(text):
    """解析简答题"""
    lines = text.split('\n')
    questions = []
    current_chapter = '其他'
    
    flat_items = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        parts = split_multi_content_line(stripped)
        if parts:
            flat_items.extend(parts)
        else:
            flat_items.append(stripped)
    
    for item in flat_items:
        if item.startswith('《') and '》' in item:
            current_chapter = item
            continue
        
        num_match = re.match(r'^(\d+)\.(.+)$', item)
        if not num_match:
            continue
        
        question_number = int(num_match.group(1))
        question_text = clean_text(num_match.group(2))
        
        questions.append({
            'type': 'short',
            'number': question_number,
            'question': question_text,
            'chapter': current_chapter
        })
    
    return questions


def parse_essay(text):
    """解析论述题"""
    lines = text.split('\n')
    questions = []
    current_chapter = '其他'
    
    current_question = None
    material_lines = []
    question_lines = []
    
    for i in range(len(lines)):
        line = lines[i].strip()
        if not line:
            continue
        
        if line.startswith('《') and '》' in line:
            current_chapter = line
            continue
        
        if re.match(r'^\d+\.', line):
            if current_question and (material_lines or question_lines):
                current_question['material'] = '\n'.join(material_lines).strip()
                current_question['question'] = '\n'.join(question_lines).strip()
                questions.append(current_question)
            
            num_match = re.match(r'^(\d+)\.(.+)$', line)
            if num_match:
                current_question = {
                    'type': 'essay',
                    'number': int(num_match.group(1)),
                    'chapter': current_chapter,
                    'material': '',
                    'question': ''
                }
                material_lines = [num_match.group(2)]
                question_lines = []
        elif current_question:
            if line.startswith('问题'):
                question_lines.append(line)
            else:
                material_lines.append(line)
    
    if current_question and (material_lines or question_lines):
        current_question['material'] = '\n'.join(material_lines).strip()
        current_question['question'] = '\n'.join(question_lines).strip()
        questions.append(current_question)
    
    return questions


def deduplicate_numbers(data):
    """处理重复题号：给重复的题号添加displayNumber区分"""
    from collections import Counter
    seen = Counter()
    for q in data:
        num = q['number']
        seen[num] += 1
    
    dupes = {n for n, c in seen.items() if c > 1}
    if not dupes:
        return data
    
    occurrence = Counter()
    for q in data:
        num = q['number']
        if num in dupes:
            occurrence[num] += 1
            if occurrence[num] == 1:
                q['displayNumber'] = str(num)
            else:
                q['displayNumber'] = f"{num}-{occurrence[num]}"
        else:
            q['displayNumber'] = str(num)
    
    return data


def generate_js_file(data, filename, type_name, count):
    """生成JS文件"""
    data = deduplicate_numbers(data)
    js_content = f'''/**
 * 习近平新时代中国特色社会主义思想概论 - {type_name}题库数据
 * 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
 * 
 * 使用说明：
 * 1. 在HTML中引入此文件：<script src="{filename}"><\/script>
 * 2. 使用全局变量 window.{type_name}Questions 访问题库数据
 * 3. 数据结构：数组，每个元素是一个题目对象
 */

window.{type_name}Questions = {json.dumps(data, ensure_ascii=False, indent=4)};

console.log('✅ {type_name}题库数据加载完成');
console.log('{type_name}题:', window.{type_name}Questions.length, '题');
'''
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(js_content)
    
    print(f'✅ 生成文件: {filename} ({count} 题)')


def main():
    print('=' * 60)
    print('  题库转换工具 v3 - 生成5个独立JS文件')
    print('=' * 60)
    print()
    
    try:
        files_config = [
            ('习概题库/习概题库单选题.txt', 'single', '单选题'),
            ('习概题库/习概题库多选题.txt', 'multiple', '多选题'),
            ('习概题库/习概题库判断题.txt', 'judge', '判断题'),
            ('习概题库/习概题库简答题.txt', 'short', '简答题'),
            ('习概题库/习概题库论述题.txt', 'essay', '论述题')
        ]
        
        all_data = {}
        
        for file_path, type_key, type_name in files_config:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    text = f.read()
                print(f'✅ 读取{type_name}文件成功')
                
                if type_key == 'single':
                    questions = parse_single_choice(text)
                elif type_key == 'multiple':
                    questions = parse_multiple_choice(text)
                elif type_key == 'judge':
                    questions = parse_judge(text)
                elif type_key == 'short':
                    questions = parse_short_answer(text)
                elif type_key == 'essay':
                    questions = parse_essay(text)
                
                print(f'   解析{type_name}: {len(questions)} 题')
                
                for q in questions[:3]:
                    preview = f'   示例: {q["number"]}. {q["question"][:60]}...'
                    if 'answer' in q:
                        preview += f' 答案: {q["answer"]}'
                    print(preview)
                
                all_data[type_key] = questions
                
            except FileNotFoundError:
                print(f'⚠️  文件不存在: {file_path}')
                all_data[type_key] = []
        
        print()
        print('=' * 60)
        print('  正在生成5个独立的JS文件...')
        print('=' * 60)
        print()
        
        generate_js_file(all_data['single'], 'questions-single.js', 'single', len(all_data['single']))
        generate_js_file(all_data['multiple'], 'questions-multiple.js', 'multiple', len(all_data['multiple']))
        generate_js_file(all_data['judge'], 'questions-judge.js', 'judge', len(all_data['judge']))
        generate_js_file(all_data['short'], 'questions-short.js', 'short', len(all_data['short']))
        generate_js_file(all_data['essay'], 'questions-essay.js', 'essay', len(all_data['essay']))
        
        total = sum(len(v) for v in all_data.values())
        
        print()
        print('=' * 60)
        print('  转换完成！')
        print('=' * 60)
        print()
        print(f'生成的文件（共 {total} 题）：')
        print('  1. questions-single.js     - 单选题')
        print('  2. questions-multiple.js   - 多选题')
        print('  3. questions-judge.js      - 判断题')
        print('  4. questions-short.js      - 简答题')
        print('  5. questions-essay.js      - 论述题')
        print()
        
    except Exception as e:
        print()
        print(f'❌ 转换失败：{e}')
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()

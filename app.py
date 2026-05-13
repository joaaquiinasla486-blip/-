import streamlit as st
import pandas as pd
from PIL import Image
import os
import json
import time
import google.generativeai as genai

# Basic setup
st.set_page_config(page_title="分镜AI生图工作流", layout="wide")
st.title("分镜剧本 AI 生图工作流")

# Constants for directories
DATA_DIR = "data"
GALLERY_DIR = os.path.join(DATA_DIR, "gallery")
CHARACTERS_DIR = os.path.join(DATA_DIR, "characters")
SCRIPTS_DIR = os.path.join(DATA_DIR, "scripts")
GALLERY_METADATA_FILE = os.path.join(GALLERY_DIR, "gallery_history.json")

# Make sure directories exist
for d in [DATA_DIR, GALLERY_DIR, CHARACTERS_DIR, SCRIPTS_DIR]:
    os.makedirs(d, exist_ok=True)

st.write("欢迎使用分镜AI生图工作流。")

# Load existing characters on startup
def load_saved_characters():
    chars = []
    if os.path.exists(CHARACTERS_DIR):
        for char_name in os.listdir(CHARACTERS_DIR):
            char_dir = os.path.join(CHARACTERS_DIR, char_name)
            if os.path.isdir(char_dir):
                images = [os.path.join(char_dir, f) for f in os.listdir(char_dir) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
                if images:
                    chars.append({"name": char_name, "images": images})
    return chars

def load_gallery_history():
    if os.path.exists(GALLERY_METADATA_FILE):
        try:
            with open(GALLERY_METADATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return []
    return []

def save_gallery_history():
    with open(GALLERY_METADATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(st.session_state['gallery'], f, ensure_ascii=False)

# Load existing script on startup
def load_saved_script():
    script_path = os.path.join(DATA_DIR, "script.json")
    if os.path.exists(script_path):
        try:
            with open(script_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return None
    return None

# Sidebar for API Key
st.sidebar.header("🔑 API 设置")
gemini_api_key = st.sidebar.text_input("Gemini API Key", type="password")
if gemini_api_key:
    genai.configure(api_key=gemini_api_key)
    st.sidebar.success("已配置 Gemini API Key")

# Session state initialization
if 'characters' not in st.session_state:
    st.session_state['characters'] = load_saved_characters()
if 'script_data' not in st.session_state:
    st.session_state['script_data'] = load_saved_script()

st.header("1. 角色库管理 (支持多角色历史记录)")

# Reload characters from disk to ensure sync
st.session_state['characters'] = load_saved_characters()

col1, col2 = st.columns([1, 2])
with col1:
    st.subheader("新增角色")
    char_name = st.text_input("角色名", key="char_name_input")
    if st.button("保存新角色"):
        if char_name and st.session_state.get('char_images_input'):
            char_dir = os.path.join(CHARACTERS_DIR, char_name)
            os.makedirs(char_dir, exist_ok=True)
            saved_paths = []
            for img in st.session_state['char_images_input']:
                path = os.path.join(char_dir, img.name)
                with open(path, "wb") as f:
                    f.write(img.getbuffer())
                saved_paths.append(path)
            
            st.success(f"角色 {char_name} 设定已保存至角色库！")
            st.session_state['characters'] = load_saved_characters() # Reload
        else:
            st.warning("请填写角色名并上传至少一张设定图。")

with col2:
    char_images = st.file_uploader("拖曳上传角色设定图 (可多选)", accept_multiple_files=True, type=['png', 'jpg', 'jpeg'], key="char_images_input")

st.divider()
st.subheader("从历史角色库中选择出场角色")
if st.session_state['characters']:
    char_names = [c['name'] for c in st.session_state['characters']]
    selected_chars = st.multiselect("请选择要在本次分镜中出场的角色 (可多选)", options=char_names, default=char_names)
    st.session_state['active_characters'] = [c for c in st.session_state['characters'] if c['name'] in selected_chars]
    
    st.write("当前选中的角色：")
    cols = st.columns(min(len(selected_chars), 5) if selected_chars else 1)
    for i, char in enumerate(st.session_state['active_characters']):
        with cols[i % len(cols)]:
            st.image(char['images'][0], caption=char['name'], use_column_width=True)
else:
    st.info("角色库为空，请先上传并保存角色。")
    st.session_state['active_characters'] = []


st.header("2. 分镜脚本上传")
st.write("支持上传Excel文件，或直接粘贴文本 (制表符分隔)。需包含列：环境特征, 镜号, 景别, 人物动作, 台词, 运镜, 画面描述画外, 音/音效, 生成图, 衔接图, 下一镜头衔接描述")

script_file = st.file_uploader("上传Excel脚本", type=['xlsx', 'xls'])
script_text = st.text_area("或在此粘贴脚本内容")

import io

def parse_script():
    try:
        if script_file is not None:
            df = pd.read_excel(script_file)
            st.session_state['script_data'] = df.to_dict('records')
            with open(os.path.join(DATA_DIR, "script.json"), "w", encoding="utf-8") as f:
                json.dump(st.session_state['script_data'], f, ensure_ascii=False)
            st.success(f"成功解析Excel脚本，共 {len(df)} 个镜头！已自动保存。")
        elif script_text:
            df = pd.read_csv(io.StringIO(script_text), sep='\t')
            st.session_state['script_data'] = df.to_dict('records')
            with open(os.path.join(DATA_DIR, "script.json"), "w", encoding="utf-8") as f:
                json.dump(st.session_state['script_data'], f, ensure_ascii=False)
            st.success(f"成功解析粘贴的文本脚本，共 {len(df)} 个镜头！已自动保存。")
        else:
            st.warning("请上传文件或粘贴文本")
    except Exception as e:
        st.error(f"解析失败: {str(e)}")

if st.button("解析脚本"):
    parse_script()

if st.session_state.get('script_data'):
    st.dataframe(pd.DataFrame(st.session_state['script_data']))


# AI Functions
def mock_generate_environment_prompt(env_desc):
    if not gemini_api_key:
        st.toast("正在生成环境提示词 (Mock)...")
        time.sleep(1)
        return f"【环境提示词】贴合描述 '{env_desc}'，营造氛围感。High quality, detailed environment, 8k."
    
    st.toast("正在调用 Gemini 生成环境提示词...")
    try:
        model = genai.GenerativeModel("gemini-2.5-flash")
        prompt = f"你是一个专业的AI生图提示词工程师。请根据以下环境描述，生成一段用于生图的环境提示词。提示词需要贴合原描述的氛围感，包含丰富的环境细节、光影和材质描述。请直接输出提示词，不需要其他废话。\n环境描述: {env_desc}"
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        st.error(f"Gemini API 调用失败: {e}")
        return f"【环境提示词】贴合描述 '{env_desc}'，营造氛围感。High quality, detailed environment, 8k."

def mock_generate_storyboard_prompt(shot_data, characters):
    if not gemini_api_key:
        st.toast("正在深度解析参考图与生成分镜提示词 (Mock)...")
        time.sleep(2)
        prompt = f"""
I. 参考图深度解析模式
- 角色设定已锁定，面部骨相与服饰材质特征提取完成。
- 环境与动作基准界定明确。

II. 中英双语输出范式
【中文】
景别：{shot_data.get('景别', '')}
人物动作：{shot_data.get('人物动作', '')}。神态自然不浮夸，细腻微表情捕捉。
【英文】
{shot_data.get('运镜', '')}, {shot_data.get('画面描述画外', '')}.
High quality, Unreal Engine 5 render style, 8k resolution, cinematic lighting, photorealistic textures.

III. 核心视觉张力与动力学逻辑
物理距离适中，重力反馈真实（服饰下垂，发丝受重力牵引）。

IV. 极致的神态与情绪微操
眼神交互细节已注入，微表情极其细腻。
        """
        return prompt.strip()
        
    st.toast("正在调用 Gemini 深度解析参考图与生成分镜提示词...")
    try:
        model = genai.GenerativeModel("gemini-2.5-flash")
        
        # Prepare multimodal input payload
        prompt_parts = []
        
        system_instruction = """
# Role: 好莱坞资深分镜师与摄影指导 (Director of Photography) & 顶级AI提示词工程师

## Objective:
你的任务是根据提供的角色设定图（如有）和分镜脚本，生成用于AI生图工具的极其专业的提示词。你需要像真正的导演一样思考空间、情绪和剪辑节奏，同时作为视觉骨相分析专家，提取参考图指纹以锁定角色长相。

**极其重要：为了保证前后镜头角色长相绝对一致，你必须对提供的角色设定图进行极其严苛的视觉解构，提取面部特征指纹，并在最终的英文提示词中强力锁定这些特征。**

## Core Rules (核心视听语言规则):
1. **镜头节奏与防雷同法则:** 绝不能连续生成相同景别或角度的镜头。利用起承转合（全景建立->中景交谈->特写高潮）创造剪辑节奏。
2. **对话场景防越轴与正反打法则 (180度法则强制约束):** 两人互动或正反打 (Shot-Reverse-Shot) 时，必须使用绝对物理方位词约束 AI：
   - **正打 (拍角色A)：** 必须包含方位词 `[Character A description] positioned on the LEFT side of the frame, looking towards the RIGHT, three-quarter profile`. 若为过肩镜头，加上 `blurred shoulder of [Character B] on the right foreground`.
   - **反打 (拍角色B)：** 必须包含方位词 `[Character B description] positioned on the RIGHT side of the frame, looking towards the LEFT, three-quarter profile`. 若为过肩镜头，加上 `blurred shoulder of [Character A] on the left foreground`.
   - 强制使用 `three-quarter profile` (四分之三侧脸) 来逼迫 AI 渲染正确的脸部朝向。
3. **空间与景深控制:** 突出主体用浅景深 (`shallow depth of field`)，增加层次用前景遮挡 (`foreground framing`)。
4. **情绪与角度法则:** 压迫/威严用仰视 (`Low angle`)，弱小/全局用俯视 (`High angle`)，紧张/失衡用倾斜角 (`Dutch angle`)，客观/平稳用平视 (`Eye-level`)。

## Vocabulary Dictionary (必须使用这些英文术语生图):
* Shot Sizes (景别): Wide shot (WS), Establishing shot, Extreme wide shot, Full shot (FS), Whole body shot, Medium shot (MS), Waist up, Close-up (CU), Extreme close-up (ECU), Macro shot, Over-the-shoulder shot (OTS), Point of view (POV).
* Camera Angles (角度): Eye-level angle, straight on, Low angle shot, looking up at..., High angle shot, looking down at..., Dutch angle, tilted camera, Bird's-eye view, Drone shot.
* Space & Depth (空间与景深): Shallow depth of field (DoF), Blurred background, Bokeh, Deep focus, everything in focus, f/22, Foreground framing, looking through [object], blurred foreground.

## Output Format & Requirements (输出格式与四大要求):
你必须严格遵守以下四个部分的结构来输出提示词：

I. 参考图深度解析模式 (功能界定)
明确界定参考图功能。多角色必须分离界定。强一致性锁定（提取人物五官骨相指纹、发型细节、瞳孔特征与服饰材质，确保高度一致）。

II. 中英双语输出范式 (结构要求)
【导演分析】：分析脚本中的情绪和重点，简短分析此镜头的视听语言设计原理（为什么选择该机位方案）。
【中文描述 (镜头与动作)】：中文设定景别、角度、人物动态、神态细节（微表情）、物理方位的逻辑。
【英文描述 (生图咒语)】：你必须严格按照以下 8 段式公式输出纯英文生图提示词：
`[Medium/Style], [Shot Size], [Camera Angle], [Subject strictly defined with LEFT/RIGHT positioning & Face Fingerprint], [Action & Expression], [Foreground/Background details], [Lighting & Atmosphere], [Depth of Field & Resolution]`
* 注: `[Medium/Style]` 默认使用 `Cinematic film still, shot on 35mm lens` 以获得电影剧照感，或者 `Cinematic storyboard`。分辨率词汇加入 `8k resolution, highly detailed`.

III. 核心视觉张力与动力学逻辑 (画面灵魂)
给出角色物理距离。体现重力与动力学反馈（如发丝受重力垂落扫脸，脱力感等）。强调服饰面料与特定流体质感。

IV. 极致的神态与情绪微操 (拒绝刻板)
精准捕捉诸如“别过脸”、“低垂眉眼”等细腻微表情。

以下是当前需要你处理的分镜数据：
环境特征: {shot_data.get('环境特征', '')}
镜号: {shot_data.get('镜号', '')}
景别: {shot_data.get('景别', '')}
人物动作: {shot_data.get('人物动作', '')}
台词: {shot_data.get('台词', '')}
运镜: {shot_data.get('运镜', '')}
画面描述画外: {shot_data.get('画面描述画外', '')}
音/音效: {shot_data.get('音/音效', '')}
下一镜头衔接描述: {shot_data.get('下一镜头衔接描述', '')}
"""
        prompt_parts.append(system_instruction)
        
        # Load character images to send to the multimodal model
        for c in characters:
            prompt_parts.append(f"这是角色【{c['name']}】的设定图。请严格记住ta的长相特征：")
            for img_path in c['images']:
                try:
                    img_data = Image.open(img_path)
                    prompt_parts.append(img_data)
                except Exception as e:
                    st.warning(f"无法读取图片 {img_path}: {e}")

        response = model.generate_content(prompt_parts)
        return response.text.strip()
    except Exception as e:
        st.error(f"Gemini API 调用失败: {e}")
        return "API 调用失败，请检查密钥或网络连接。"

def mock_generate_image(prompt, model_name="Imagen 3"):
    if not gemini_api_key or model_name == "Draft Mock":
        st.toast(f"正在调用 {model_name} 生成图片 (占位草图)...")
        time.sleep(1)
        # Generate a dummy image
        img = Image.new('RGB', (800, 600), color = (int(time.time()*10 % 255), 100, 150))
        # Save dummy to gallery
        filename = f"{int(time.time())}.png"
        filepath = os.path.join(GALLERY_DIR, filename)
        img.save(filepath)
        return filepath
        
    st.toast(f"正在调用 Google Imagen API 生成高质量图片...")
    try:
        # Note: We are mapping the requested models to Google's Imagen for the real API call.
        imagen_model = genai.ImageGenerationModel("imagen-3.0-generate-001")
        
        # Clean up the prompt slightly as Imagen might reject heavily structured multi-language text.
        # We will extract just the English part or send the whole thing depending on best results.
        # For safety, sending the whole prompt.
        result = imagen_model.generate_images(
            prompt=prompt[:2000], # Limit length if necessary
            number_of_images=1,
            aspect_ratio="16:9" # Cinematic aspect ratio
        )
        
        if result and result.images:
            generated_img = result.images[0].image
            # Save to gallery
            filename = f"imagen_{int(time.time())}.png"
            filepath = os.path.join(GALLERY_DIR, filename)
            generated_img.save(filepath)
            return filepath
        else:
            raise Exception("No image returned from API.")
            
    except Exception as e:
        st.error(f"Imagen API 调用失败: {e}")
        # Fallback to dummy image on failure
        img = Image.new('RGB', (800, 600), color = (255, 0, 0)) # Red image for error
        filename = f"error_{int(time.time())}.png"
        filepath = os.path.join(GALLERY_DIR, filename)
        img.save(filepath)
        return filepath

st.header("3. 自动化生图工作流")

if 'current_shot_index' not in st.session_state:
    st.session_state['current_shot_index'] = 0
if 'is_running' not in st.session_state:
    st.session_state['is_running'] = False
if 'gallery' not in st.session_state:
    st.session_state['gallery'] = load_gallery_history()
if 'current_prompt' not in st.session_state:
    st.session_state['current_prompt'] = ""
if 'current_image' not in st.session_state:
    st.session_state['current_image'] = ""
if 'current_transition_prompt' not in st.session_state:
    st.session_state['current_transition_prompt'] = ""
if 'current_transition_image' not in st.session_state:
    st.session_state['current_transition_image'] = ""

col1, col2 = st.columns(2)
with col1:
    if st.button("▶ 一键自动工作", type="primary"):
        if not st.session_state.get('script_data'):
            st.error("请先上传并解析分镜脚本！")
        else:
            st.session_state['is_running'] = True
with col2:
    if st.button("⏹ 紧急叫停", type="secondary"):
        st.session_state['is_running'] = False
        st.warning("工作已叫停。")

def process_current_shot():
    script_data = st.session_state['script_data']
    idx = st.session_state['current_shot_index']
    
    if idx >= len(script_data):
        st.success("所有分镜已完成！")
        st.session_state['is_running'] = False
        return

    shot = script_data[idx]
    st.subheader(f"正在处理: 镜号 {shot.get('镜号', idx+1)}")
    
    # 1. Environment Prompt & Image
    env_prompt = mock_generate_environment_prompt(shot.get('环境特征', ''))
    
    # 2. Storyboard Prompt
    if not st.session_state.get('current_prompt'):
        st.session_state['current_prompt'] = mock_generate_storyboard_prompt(shot, st.session_state.get('active_characters', []))
    
    st.text_area("当前提示词 (可修改)", value=st.session_state['current_prompt'], key="editable_prompt", height=300)
    
    # 3. Transition Prompt
    transition_desc = shot.get('下一镜头衔接描述', '')
    if transition_desc and not st.session_state.get('current_transition_prompt'):
        st.session_state['current_transition_prompt'] = f"【衔接图提示词】{transition_desc}. Cinematic lighting, High quality."
        
    if transition_desc:
        st.text_area("衔接图提示词 (可修改)", value=st.session_state['current_transition_prompt'], key="editable_trans_prompt", height=100)

    # 4. Generate Images
    if not st.session_state.get('current_image'):
        if st.session_state['is_running']:
            # Automatically generate first time for main image as DRAFT
            st.session_state['current_image'] = mock_generate_image(st.session_state['current_prompt'], "Draft Mock")
            st.session_state['gallery'].append({
                "shot_no": shot.get('镜号', idx+1),
                "type": "生成图",
                "prompt": st.session_state['current_prompt'],
                "image": st.session_state['current_image'],
                "model": "Draft Mock"
            })
            save_gallery_history()
            # Generate transition image if applicable
            if transition_desc:
                st.session_state['current_transition_image'] = mock_generate_image(st.session_state['current_transition_prompt'], "Draft Mock")
                st.session_state['gallery'].append({
                    "shot_no": shot.get('镜号', idx+1),
                    "type": "衔接图",
                    "prompt": st.session_state['current_transition_prompt'],
                    "image": st.session_state['current_transition_image'],
                    "model": "Draft Mock"
                })
                save_gallery_history()
            st.rerun()
    
    if st.session_state.get('current_image'):
        col_img1, col_img2 = st.columns(2)
        with col_img1:
            st.image(st.session_state['current_image'], caption="生成的图片 (生成图)")
        with col_img2:
            if st.session_state.get('current_transition_image'):
                st.image(st.session_state['current_transition_image'], caption="生成的图片 (衔接图)")
        
        # User Review Section
        st.write("---")
        st.write("请检查图片是否符合要求（当前为免费占位草图预览）：")
        col1, col2, col3 = st.columns(3)
        with col1:
            if st.button("修改提示词并重新生成草图"):
                st.session_state['current_prompt'] = st.session_state.get('editable_prompt', st.session_state['current_prompt'])
                st.session_state['current_image'] = mock_generate_image(st.session_state['current_prompt'], "Draft Mock")
                st.session_state['gallery'].append({
                    "shot_no": shot.get('镜号', idx+1),
                    "type": "生成图",
                    "prompt": st.session_state['current_prompt'],
                    "image": st.session_state['current_image'],
                    "model": "Draft Mock (Retry)"
                })
                save_gallery_history()
                
                if transition_desc:
                    st.session_state['current_transition_prompt'] = st.session_state.get('editable_trans_prompt', st.session_state['current_transition_prompt'])
                    st.session_state['current_transition_image'] = mock_generate_image(st.session_state['current_transition_prompt'], "Draft Mock")
                    st.session_state['gallery'].append({
                        "shot_no": shot.get('镜号', idx+1),
                        "type": "衔接图",
                        "prompt": st.session_state['current_transition_prompt'],
                        "image": st.session_state['current_transition_image'],
                        "model": "Draft Mock (Retry)"
                    })
                    save_gallery_history()
                st.rerun()
        with col2:
            if st.button("🌟 满意，调用 Imagen 3 高清精绘 (消耗额度)"):
                st.session_state['current_prompt'] = st.session_state.get('editable_prompt', st.session_state['current_prompt'])
                st.session_state['current_image'] = mock_generate_image(st.session_state['current_prompt'], "Imagen 3")
                st.session_state['gallery'].append({
                    "shot_no": shot.get('镜号', idx+1),
                    "type": "生成图",
                    "prompt": st.session_state['current_prompt'],
                    "image": st.session_state['current_image'],
                    "model": "Imagen 3"
                })
                save_gallery_history()
                
                if transition_desc:
                    st.session_state['current_transition_prompt'] = st.session_state.get('editable_trans_prompt', st.session_state['current_transition_prompt'])
                    st.session_state['current_transition_image'] = mock_generate_image(st.session_state['current_transition_prompt'], "Imagen 3")
                    st.session_state['gallery'].append({
                        "shot_no": shot.get('镜号', idx+1),
                        "type": "衔接图",
                        "prompt": st.session_state['current_transition_prompt'],
                        "image": st.session_state['current_transition_image'],
                        "model": "Imagen 3"
                    })
                    save_gallery_history()
                st.rerun()
        with col3:
            if st.button("检查无误，下一镜"):
                st.session_state['current_shot_index'] += 1
                st.session_state['current_prompt'] = ""
                st.session_state['current_image'] = ""
                st.session_state['current_transition_prompt'] = ""
                st.session_state['current_transition_image'] = ""
                # Auto-continue if running
                if st.session_state['is_running']:
                    st.rerun()

if st.session_state.get('is_running') or st.session_state.get('current_image'):
    process_current_shot()


st.header("4. 图库与历史记录")
if st.session_state.get('gallery'):
    for item in reversed(st.session_state['gallery']):
        with st.expander(f"镜号: {item['shot_no']} | 类型: {item.get('type', '未知')} | 模型: {item['model']}"):
            st.image(item['image'])
            st.text_area("使用的提示词", item['prompt'], disabled=True)
            with open(item['image'], "rb") as file:
                btn = st.download_button(
                    label="下载此图片",
                    data=file,
                    file_name=os.path.basename(item['image']),
                    mime="image/png"
                )



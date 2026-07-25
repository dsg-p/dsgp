import dsgp.load_lib as load_lib

def extract_target_function_name(content_str):
    """
    C言語の関数呼び出し文字列から、正規表現を用いて純粋な関数名のみを抽出する関数。
    """
    match = load_lib.re.search(r'\b(\w+)\s*\(', content_str)
    if match:
        return match.group(1)
    return None

def build_defined_functions_set(abstracted_project_functions_list):
    """
    プロジェクト内に実際に定義されている関数の名前を抽出し、
    ハッシュ探索が高速な集合（set）として構築する関数。
    """
    defined_functions = set()
    for func_info in abstracted_project_functions_list:
        func_name = func_info.get("name")
        if func_name:
            defined_functions.add(func_name)
    return defined_functions

def write_lines_to_pu_file(all_lines_list, output_file_path):
    """
    書き出すべきPlantUMLコマンドの全行リストを受け取り、
    指定されたパスのファイルへ改行コード付きで純粋に書き出す関数。
    """
    with open(output_file_path, "w", encoding="utf-8") as f:
        for line in all_lines_list:
            f.write(line + "\n")



def format_loop_node_lines(loop_node):
    """
    loop 変数 ∈ [開始値, 終了値] という形式のコマンド文字列を生成して返却する関数。
    """
    index_var = loop_node.get("index_var", "unknown")
    start = loop_node.get("start", "unknown")
    end = loop_node.get("end", "unknown")
    return [f"loop {index_var} ∈ [{start}, {end}]"]


def format_condition_node_lines(condition_node):
    """
    ConditionNodeに内包されている最初のブランチ（インデックス0）から条件式を取得し、
    UMLの分岐開始コマンド文字列リストを生成して返却する関数。
    """
    branches = condition_node.get("branches", [])
    condition = "unknown"
    if branches:
        condition = branches[0].get("condition", "unknown")
    return [f"alt {condition}"]


def format_branch_marker_node_lines(branch_marker_node):
    """
    BranchMarkerNodeが保持するcondition属性を取得し、
    排他分岐の切り替わりを示すUMLコマンド文字列リストを生成して返却する関数。
    """
    condition = branch_marker_node.get("condition", "else")
    return [f"else {condition}"]

def format_block_end_node_lines():
    """
    制御ブロックの終了を示す end の文字列コマンドを生成し、
    リスト形式で返却する関数。
    """
    return ["end"]


def group_functions_by_file_path(ordered_functions, func_path_map, duplicated_set, entry_func_name):
    """
    登場順に整列された関数名一覧を、それぞれの出自ファイルパスごとに
    グループ化し、重複関数への表示名付与もあわせて行う関数。
    """

    grouped_data = {}
    
    # 登場順に従って関数を走査し、ファイルパスごとにリストへ登録
    all_target_funcs = []
    if entry_func_name in func_path_map:
        all_target_funcs.append(entry_func_name)
        
    for func_name in ordered_functions:
        if func_name != entry_func_name and func_name not in all_target_funcs:
            all_target_funcs.append(func_name)
            
    # 未呼び出し関数も含めて全関数を登録対象に含める
    for func_name in func_path_map.keys():
        if func_name not in all_target_funcs:
            all_target_funcs.append(func_name)
            
    for func_name in all_target_funcs:
        file_path = func_path_map.get(func_name, "Unknown")
        if file_path not in grouped_data:
            grouped_data[file_path] = []
            
        display_name = f"{func_name} (※ 重複)" if func_name in duplicated_set else func_name
        grouped_data[file_path].append({
            "func_name": func_name,
            "display_name": display_name
        })
        
    return grouped_data


def assign_color_to_file_paths(file_paths):
    """
    ファイルパスの一覧を受け取り、あらかじめ用意された色パレットから
    順番に色を割り当てたファイルパス→色のマップを構築する関数。
    """

    color_palette = [
        "#FFE4E1",
        "#E6E6FA",
        "#E0FFFF",
        "#F0FFF0",
        "#FFFACD",
        "#FAFAD2",
        "#F5F5DC",
        "#FFE4C4"
    ]
    path_color_map = {}
    for index, file_path in enumerate(file_paths):
        color_code = color_palette[index % len(color_palette)]
        path_color_map[file_path] = color_code
    return path_color_map


def generate_box_declaration_lines(grouped_data, path_color_map):
    """
    ファイルパスごとにグループ化された関数一覧から、
    PlantUMLのbox構文およびparticipant宣言の行リストを生成する関数。
    """

    lines = []
    for file_path, func_list in grouped_data.items():
        color_code = path_color_map.get(file_path, "#FFFFFF")
        lines.append(f'box "{file_path}" {color_code}')
        for func_info in func_list:
            func_name = func_info["func_name"]
            display_name = func_info["display_name"]
            lines.append(f'participant "{display_name}" as {func_name}')
        lines.append("end box")
    return lines


def generate_uml_header_lines(abstracted_project_functions_list, scheduled_execution_list, entry_func_name="main"):
    """
    @startumlから始まる初期宣言部を生成する関数。
    時系列実行スケジュールにおける関数の登場順（呼び出し順）に基づいて
    ファイルパスごとにboxでグループ化および色分けをし、participantを左から右へ宣言する。
    エントリポイント関数名（entry_func_name）を起点として初期宣言および起動文を生成する。
    """
    lines = []
    lines.append("@startuml")
    lines.append('actor "Host OS" as host')
    
    # 1. 関数名から出自ファイルパスを引き当てるマップと重複フラグの抽出
    func_path_map = {}
    duplicated_set = set()
    
    for func_info in abstracted_project_functions_list:
        func_name = func_info.get("name")
        file_path = func_info.get("file_path", "")
        abstract_nodes = func_info.get("abstract_nodes", [])
        
        if func_name:
            func_path_map[func_name] = file_path
            for node in abstract_nodes:
                if node.get("node_type") == "ActionNode" and node.get("content") == "__DUPLICATED__":
                    duplicated_set.add(func_name)
                    break
            
    # 2. スケジュールを走査し、登場順（呼び出し順）に従って重複なく関数名を収集
    ordered_functions = []
    for node in scheduled_execution_list:
        if node.get("node_type") == "ActionNode" and node.get("action_type") == "call":
            content_str = node.get("content", "").strip()
            match = load_lib.re.search(r'\b(\w+)\s*\(', content_str)
            if match:
                called_func = match.group(1)
                if called_func in func_path_map and called_func not in ordered_functions:
                    ordered_functions.append(called_func)
                    
    # 3. ファイルパスごとのグループ化処理を実行（外部ヘルパー関数へ委譲）
    grouped_data = group_functions_by_file_path(
        ordered_functions,
        func_path_map,
        duplicated_set,
        entry_func_name
    )
    
    # 4. ファイルパスに対するカラー割り当て処理を実行（外部ヘルパー関数へ委譲）
    path_color_map = assign_color_to_file_paths(list(grouped_data.keys()))
    
    # 5. box構文の宣言ライン群を生成（外部ヘルパー関数へ委譲）
    box_lines = generate_box_declaration_lines(grouped_data, path_color_map)
    lines.extend(box_lines)
            
    lines.append('participant "外部" as 外部')
    
    # 6. シーケンスの初期キック文を生成
    lines.append(f"host -> {entry_func_name} : {entry_func_name}()")
    lines.append(f"activate {entry_func_name}")
    return lines



def generate_uml_footer_lines():
    """
    シーケンス図の終端宣言である @enduml のみを生成する関数。
    """
    return [
        "@enduml"
    ]


def handle_action_node_lines(action_node, current_call_stack, defined_functions_set):
    """
    ActionNodeを解析し、statementのスキップ、callによるメッセージ線とライフラインの活性化、
    returnによるメッセージ線とライフラインの非活性化を1対1で機械的にマッピングする関数。
    """
    action_type = action_node.get("action_type")
    content = action_node.get("content", "").strip()
    comment_str = action_node.get("comment", "")
    
    # C言語の文字列内の改行コード等を適切にエスケープ処理
    content_escaped = content.replace("\n", "\\n")
    
    # 1. statement（純粋な代入文等）の場合は、将来の拡張を見据えつつ、現段階では一律スキップ
    if action_type == "statement":
        return []
        
    # 2. 関数呼び出し（call）の場合の処理
    elif action_type == "call":
        lines = []
        caller = current_call_stack[-1] if current_call_stack else "main"
        
        # 提出済みの下流関数を用いて純粋な関数名を抽出
        target_func = extract_target_function_name(content)
        
        # マーカー清掃とコメントフォーマットを適用したラベル文字列を生成
        formatted_label = format_uml_message_label(content_escaped, comment_str)
        
        if target_func in defined_functions_set:
            # 内部関数の場合は呼び出し線を生成し、スタックを更新して活性化
            lines.append(f"{caller} -> {target_func} : {formatted_label}")
            lines.append(f"activate {target_func}")
            current_call_stack.append(target_func)
        else:
            # 外部関数の場合は一律で「外部」を宛先とし、即時復帰の往復ライフラインをセットで生成
            lines.append(f"{caller} -> 外部 : {formatted_label}")
            lines.append("activate 外部")
            lines.append(f"外部 -> {caller} : return")
            lines.append("deactivate 外部")
        return lines
        
    # 3. 関数からの復帰（return）の場合の処理
    elif action_type == "return":
        lines = []
        if len(current_call_stack) >= 2:
            current_func = current_call_stack[-1]
            caller_func = current_call_stack[-2]
            
            lines.append(f"{current_func} -> {caller_func} : {content_escaped}")
            lines.append(f"deactivate {current_func}")
            current_call_stack.pop()
        elif len(current_call_stack) == 1:
            current_func = current_call_stack[-1]
            lines.append(f"{current_func} -> host : {content_escaped}")
            lines.append(f"deactivate {current_func}")
            current_call_stack.pop()
        return lines
        
    return []


def clean_statement_marker(statement_str):
    """
    ステートメント文字列内に含まれる一時的なマーカー（__COMMENT_ID_X__）を
    正規表現を用いて完全に除去し、クリーンなコード文字列へ整律する関数。
    """
    if not statement_str:
        return ""
    
    # バックスラッシュを伴うエスケープシーケンス（\n, \t等）がPlantUML側で
    # 制御文字として誤解釈されないよう、バックスラッシュ自体を先に二重化する
    escaped = statement_str.replace("\\", "\\\\")
    
    # マーカー文字列（__COMMENT_ID_数字__）を空文字へ置換
    cleaned = load_lib.re.sub(r'__COMMENT_ID_\d+__', '', escaped)
    
    # 連続する不要な空白文字を単一のスペースへ正規化
    return " ".join(cleaned.split())


def format_uml_message_label(content_str, comment_str):
    """
    メッセージ線（矢印 ->）のラベル文字列を構築する関数。
    コメント情報が存在する場合は '// コメント内容 \n 呼び出し文' の形式へフォーマットする。
    """
    # コード本文内に残存する前処理用マーカーを完全に除去・清掃する
    clean_content = clean_statement_marker(content_str)
    
    if not comment_str:
        return clean_content
    
    clean_comment = comment_str.strip()
    return f"{clean_comment} \\n {clean_content}"


def generate_uml_body_lines(scheduled_execution_list, defined_functions_set, entry_func_name):
    """
    平坦化された時系列リストを巡回し、ノードの型に応じて
    適切な文字列フォーマットハンドラへ処理を振り分け、全体の本体テキストを構築する関数。
    """
    body_lines = []
    current_call_stack = [entry_func_name]
    
    for node in scheduled_execution_list:
        node_type = node.get("node_type")
        
        if node_type == "LoopNode":
            body_lines.extend(format_loop_node_lines(node))
            
        elif node_type == "ConditionNode":
            body_lines.extend(format_condition_node_lines(node))
            
        elif node_type == "BranchMarkerNode":
            body_lines.extend(format_branch_marker_node_lines(node))
            
        elif node_type == "BlockEndNode":
            body_lines.extend(format_block_end_node_lines())
            
        elif node_type == "ActionNode":
            body_lines.extend(handle_action_node_lines(node, current_call_stack, defined_functions_set))
            
    return body_lines


def execute_plantuml_translation(scheduled_execution_list, abstracted_project_functions_list, output_file_path, entry_func_name="main"):
    """
    UMLテキスト出力フェーズのトップエントリポイント。
    各部品関数を順番に直列呼び出しし、最終的な.puファイルを生成する役割に徹する。
    """
    # 1. 内部関数名のハッシュセットを事前構築
    defined_functions_set = build_defined_functions_set(abstracted_project_functions_list)
    
    # 2. 各セクションのPlantUMLコマンド文字列リストを順次生成
    header_lines = generate_uml_header_lines(abstracted_project_functions_list, scheduled_execution_list, entry_func_name)
    body_lines = generate_uml_body_lines(scheduled_execution_list, defined_functions_set, entry_func_name)
    footer_lines = generate_uml_footer_lines()
    
    # 3. 全行データを単一のリストに結合
    all_lines = header_lines + body_lines + footer_lines
    
    # 4. ファイル入出力関数へ委譲して書き出しを実行
    write_lines_to_pu_file(all_lines, output_file_path)


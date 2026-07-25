import dsgp.load_lib as load_lib

def build_function_lookup_map(abstracted_project_functions_list):
    """
    プロジェクト内の全関数を走査し、関数名をキー、その関数情報（抽象化ノードリスト）
    を値として保持するハッシュ探索用マップを構築する。
    """
    function_map = {}
    for func_info in abstracted_project_functions_list:
        func_name = func_info.get("name")
        if func_name:
            function_map[func_name] = func_info.get("abstract_nodes", [])
    return function_map

def find_main_function_node(abstracted_project_functions_list, entry_func_name="main"):
    """
    プロジェクト全体の関数リストからnameがentry_func_nameであるものを探索し、
    そのabstract_nodesリストの参照を返す関数。
    """
    for func_info in abstracted_project_functions_list:
        if func_info.get("name") == entry_func_name:
            return func_info.get("abstract_nodes", [])
    return []


def append_to_schedule(node, scheduled_list):
    """
    指定されたノードを時系列スケジュール配列に安全に追加する関数。
    """
    if node:
        scheduled_list.append(node)



def handle_call_node_scheduling(call_node, function_map, scheduled_list, call_stack):
    """
    関数呼び出しノードを処理する専門ハンドラ。
    呼び出し元ノードのcontentから正規表現を用いて呼び出し先関数名を正確に抽出し、
    コールスタックによる無限再帰検知を行いながら、呼び出し先関数の内部ノードを時系列スケジュールに再帰展開する。
    末尾ノードの重複登録を避けるため、再帰走査側への委譲に一元化する。
    """
    # 1. 呼び出し元ノードをスケジュールに記録
    scheduled_list.append(call_node)
    
    # 2. 呼び出し元ノード自身のcontentから、正規表現を用いて純粋な関数名（文字列）を正確に抽出
    content_str = call_node.get("content", "").strip()
    match = load_lib.re.search(r'\b(\w+)\s*\(', content_str)
    
    if match:
        destination_func_name = match.group(1)
        
        # 3. コールスタックを用いて無限再帰（循環参照）を厳格に検知
        if destination_func_name in call_stack:
            load_lib.sys.stderr.write(
                f"[ERROR] Infinite recursion detected: "
                f"Function '{destination_func_name}' is called circularly. "
                f"Current Call Stack: {call_stack}\n"
            )
            load_lib.sys.exit(1)
        
        # 4. 呼び出し先関数名をスタックに登録して遷移
        call_stack.append(destination_func_name)
        
        # 探索用マップから呼び出し先関数の本体（抽象化ノードリスト）を取得して再帰走査
        called_function_nodes = function_map.get(destination_func_name, [])
        serialize_nodes_recursive(called_function_nodes, function_map, scheduled_list, call_stack)
        
        # 5. 呼び出し先関数の走査完了後、スタックから削除して復帰
        call_stack.pop()



def handle_condition_node_scheduling(condition_node, function_map, scheduled_list, call_stack):
    """
    ConditionNodeを受け取り、内包される全ブランチのbodyを再帰走査関数に委譲する関数。
    後続フェーズがPlantUMLのelseおよびendを検知できるよう、ブランチ境界マーカーとBlockEndNodeをスケジュールに挿入する。
    """
    # 1. 条件分岐の開始ノードをスケジュールに記録（出力側はここでaltを認識する）
    scheduled_list.append(condition_node)
    
    branches = condition_node.get("branches", [])
    
    for idx, branch in enumerate(branches):
        # 2. 2つ目以降のブランチ（else if / else）の走査直前に、境界マーカーノードを挿入
        if idx > 0:
            branch_marker = {
                "node_type": "BranchMarkerNode",
                "condition": branch.get("condition", "else")
            }
            scheduled_list.append(branch_marker)
        
        # 3. 各ブランチのbodyに含まれるノードリストを再帰的に走査してスケジュールに追加
        serialize_nodes_recursive(branch.get("body", []), function_map, scheduled_list, call_stack)
        
    # 4. すべてのブランチの走査完了後、条件分岐全体の終端を示すBlockEndNodeを確実に挿入
    block_end_node = {
        "node_type": "BlockEndNode"
    }
    scheduled_list.append(block_end_node)



def handle_loop_node_scheduling(loop_node, function_map, scheduled_list, call_stack):
    """
    LoopNodeを受け取り、内包されるbodyのノードリストを再帰走査関数に委譲する関数。
    後続フェーズがPlantUMLのendおよびインデント復帰を検知できるよう、BlockEndNodeをスケジュールに挿入する。
    """
    # 1. ループの開始ノードをスケジュールに記録（出力側はここでloopを認識する）
    scheduled_list.append(loop_node)
    
    # 2. ループのbodyに含まれるノードリストを再帰的に走査してスケジュールに追加
    serialize_nodes_recursive(loop_node.get("body", []), function_map, scheduled_list, call_stack)
    
    # 3. ループ全体の終端を示すBlockEndNodeを確実に挿入
    block_end_node = {
        "node_type": "BlockEndNode"
    }
    scheduled_list.append(block_end_node)




def serialize_nodes_recursive(nodes_list, function_map, scheduled_list, call_stack):
    """
    ノードリストを巡回し、ノードの属性に応じて各専門ハンドラ関数へ処理を振り分けるディスパッチャ関数。
    無限再帰防止のためのcall_stackを各ハンドラへ正確に伝播させる。
    """
    for node in nodes_list:
        node_type = node.get("node_type")
        
        if node_type == "ActionNode":
            if node.get("action_type") == "call":
                handle_call_node_scheduling(node, function_map, scheduled_list, call_stack)
            else:
                scheduled_list.append(node)
                
        elif node_type == "ConditionNode":
            handle_condition_node_scheduling(node, function_map, scheduled_list, call_stack)
            
        elif node_type == "LoopNode":
            handle_loop_node_scheduling(node, function_map, scheduled_list, call_stack)




def calculate_next_indent_level(node, current_indent):
    """
    ノードの属性や内部構造を解析し、時系列が次の階層に深く潜るべきか、
    あるいは元の階層に復帰すべきかを判定して、次に適用すべきインデントの深さを計算して返却する関数。
    """
    node_type = node.get("node_type")
    calculated_indent = current_indent
    
    if node_type == "ConditionNode":
        branches = node.get("branches", [])
        for b_idx, branch in enumerate(branches):
            condition = branch.get("condition", "else")
            # 各ブランチの条件式を漏れなく出力
            print(f"{'    ' * current_indent}  [Branch Info] Index: {b_idx}, Condition: {condition}")
        # ブロック内部へ進入するためインデントを増加
        calculated_indent = current_indent + 1
        
    elif node_type == "LoopNode":
        index_var = node.get("index_var")
        # 上流のデータ構造に合わせ、startとendのキーからそれぞれ範囲情報を確実に取得
        start_val = node.get("start", "unknown")
        end_val = node.get("end", "unknown")
        range_info = f"{start_val} -> {end_val}"
        
        # ループの情報を詳細に出力
        print(f"{'    ' * current_indent}  [Loop Info] Var: {index_var}, Range: {range_info}")
        # ブロック内部へ進入するためインデントを増加
        calculated_indent = current_indent + 1
        
    elif node_type == "BlockEndNode":
        # ブロックの終端を示すノード属性を検知した場合はインデントを減少
        calculated_indent = current_indent - 1
        if calculated_indent < 0:
            calculated_indent = 0
            
    return calculated_indent


def print_single_node_with_indent(index, node, indent_level):
    """
    単一のノードの型を識別し、現在のインデント深さに応じた空白スペースを付与して出力する関数。
    ノードの属性に応じて次のインデントレベルを計算し、呼び出し元へ返却する。
    """
    node_type = node.get("node_type")
    
    # 現在のインデントレベルに応じた空白文字列を生成（1レベル＝4スペース）
    indent_space = "    " * indent_level
    
    # 時系列順序を示すインデックスとノード型を出力
    print(f"{indent_space}[{index:03d}] Node Type: {node_type}")
    
    # ノード型に応じた詳細情報の出力とインデントの計算
    if node_type == "ActionNode":
        action_type = node.get("action_type")
        content = node.get("content")
        print(f"{indent_space}      [Action] Type: {action_type}, Content: {content}")
        # 通常のアクションノードはインデントを変更しない
        next_indent_level = indent_level
        
    elif node_type in ("ConditionNode", "LoopNode", "BlockEndNode"):
        # 構造の分岐・反復・終端を司るノードは専門関数にインデント計算と詳細出力を委譲
        next_indent_level = calculate_next_indent_level(node, indent_level)
        
    else:
        # 未知のノード型に対するフォールバック
        next_indent_level = indent_level
        
    return next_indent_level



def print_scheduled_ir_data(scheduled_execution_list):
    """
    時系列順に平坦化された抽象化ノードのスケジュール配列を走査し、
    各ノードの階層の深さ（インデント）を正確に管理しながらコンソールへ出力するメイン統括関数。
    """
    print("\n--- Scheduled Execution Sequence ---")
    
    # ネストの深さを物理的に管理するための整数型変数を初期化
    current_indent_level = 0
    
    # スケジュールリストを先頭から時系列順に1要素ずつ走査
    for index, node in enumerate(scheduled_execution_list):
        # 単一ノード出力専門関数へ処理を委譲し、次のノードのための最新のインデント深さを受け取る
        current_indent_level = print_single_node_with_indent(
            index, 
            node, 
            current_indent_level
        )

def generate_execution_schedule(abstracted_project_functions_list, entry_func_name="main"):
    """
    スケジューリングフェーズの窓口関数。全体の初期化と走査を統括し、
    無限再帰を防止するためのコールスタックを管理しながら
    時系列に平坦化された実行スケジュール配列を返却する。
    """
    # 1. 効率的な関数探索のためハッシュマップを構築
    function_map = build_function_lookup_map(abstracted_project_functions_list)
    
    # 2. 時系列の起点となるエントリポイント関数のノードリストを取得
    main_nodes = find_main_function_node(abstracted_project_functions_list, entry_func_name)
    
    # 3. 最終的な直列スケジュール配列を初期化
    scheduled_execution_list = []
    
    # 4. 無限再帰・循環参照検知用のコールスタックを初期化し、起点を登録
    call_stack = []
    call_stack.append(entry_func_name)
    
    # 5. コールスタックを伝播させながら、再帰的シリアライズ処理を開始
    serialize_nodes_recursive(main_nodes, function_map, scheduled_execution_list, call_stack)

    # 6. returnの直前に平坦化されたスケジュールデータのログ出力関数をコール
    print_scheduled_ir_data(scheduled_execution_list)
    
    return scheduled_execution_list





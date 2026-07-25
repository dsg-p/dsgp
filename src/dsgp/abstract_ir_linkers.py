import dsgp.load_lib as load_lib

def find_return_node_pointer(abstract_nodes):
    """
    呼び出し先関数のノードリストを末尾から逆方向に走査し、
    returnを持つActionNode（存在しない場合は最終要素）への参照ポインタを返す関数。
    """
    if not abstract_nodes:
        return None
        
    # 末尾から逆方向に走査して return ノードを探索
    for node in reversed(abstract_nodes):
        if node.get("node_type") == "ActionNode" and node.get("action_type") == "return":
            return node
            
    # return が存在しない場合はリストの最終要素を返却
    return abstract_nodes[-1]


def build_function_lookup_map(abstracted_project_functions_list):
    """
    プロジェクト全体の関数リストから、関数名をキーとし、
    その関数のabstract_nodesへの参照を値としたO(1)探索用のハッシュマップを構築する関数。
    """
    function_map = {}
    
    for func_info in abstracted_project_functions_list:
        func_name = func_info.get("name")
        abstract_nodes = func_info.get("abstract_nodes")
        
        if func_name:
            function_map[func_name] = abstract_nodes
            
    return function_map


def attach_jump_links_to_call_node(statement_dict, function_map):
    """
    単一のCallノードに対して、ハッシュマップから呼び出し先関数を検索し、
    進入ポインタ(jump_destination)と復帰ポインタ(jump_return)を動的に拡張・付与する関数。
    """
    if statement_dict.get("node_type") != "ActionNode" or statement_dict.get("action_type") != "call":
        return

    content_str = statement_dict.get("content", "").strip()
    
    # 代入文を伴う形式（変数 = 関数名(...)）も含め、呼び出されている関数名を正確に抽出
    # 最初に出現する「単語 + 開き丸括弧」の組み合わせを探索する
    match = load_lib.re.search(r'\b(\w+)\s*\(', content_str)
    if not match:
        return
        
    called_func_name = match.group(1)
    
    # ハッシュ探索用マップから呼び出し先関数のノードリストをO(1)で引き当てる
    target_abstract_nodes = function_map.get(called_func_name)
    
    if target_abstract_nodes:
        # 1. 進入ポインタ：呼び出し先関数のノードリストの先頭要素への参照を格納
        statement_dict["jump_destination"] = target_abstract_nodes[0]
        
        # 2. 復帰ポインタ：専門の探索関数を呼び出して return ノード（または最終要素）への参照を格納
        return_node_pointer = find_return_node_pointer(target_abstract_nodes)
        statement_dict["jump_return"] = return_node_pointer


def traverse_and_resolve_links_recursive(nodes_list, function_map):
    """
    IRの木構造を再帰的に走査し、Callノードを発見した際に
    専門のリンク付与関数を呼び出して参照ポインタを拡張する関数。
    """
    for node in nodes_list:
        # ActionNode(call) を検知した場合はリンクを付与
        if node.get("node_type") == "ActionNode" and node.get("action_type") == "call":
            attach_jump_links_to_call_node(node, function_map)
            
        # ConditionNode の場合、各ブランチの body を再帰的に走査
        elif node.get("node_type") == "ConditionNode":
            for branch in node.get("branches", []):
                traverse_and_resolve_links_recursive(branch.get("body", []), function_map)
                
        # LoopNode の場合、body を再帰的に走査
        elif node.get("node_type") == "LoopNode":
            traverse_and_resolve_links_recursive(node.get("body", []), function_map)


def print_linked_ir_project_data(abstracted_project_functions_list):
    """
    関数呼び出しリンクが拡張されたプロジェクト全体のIRデータを、
    デバッグ用にコンソールへ可視化するエントリポイント関数。
    """
    print("\n--- abstract_ir_linkers ------------------")
    for func_info in abstracted_project_functions_list:
        func_name = func_info.get("name", "unknown")
        file_path = func_info.get("file_path", "unknown")
        print(f"--- Function: {func_name} ({file_path}) ---")
        
        for node in func_info.get("abstract_nodes", []):
            print_linked_node_recursive(node, indent_level=1)


def print_linked_node_recursive(node, indent_level):
    """
    リンク情報を含む抽象中間表現ノードを再帰的に出力する関数。
    """
    indent = "  " * indent_level
    node_type = node.get("node_type", "unknown")
    print(f"{indent}Node Type: {node_type}")
    
    # ノード情報の出力
    if node_type == "ActionNode":
        print(f"{indent}  Action Type: {node.get('action_type')}")
        print(f"{indent}  Content: {node.get('content')}")
        # リンク情報の出力
        if "jump_destination" in node or "jump_return" in node:
            print(f"{indent}  [Link Info]:")
            if node.get("jump_destination"):
                dest = node["jump_destination"]
                print(f"{indent}    -> jump_destination: {dest.get('node_type')} ({dest.get('action_type', '')}: {dest.get('content', '')[:20]}...)")
            if node.get("jump_return"):
                ret = node["jump_return"]
                print(f"{indent}    -> jump_return: {ret.get('node_type')} ({ret.get('action_type', '')}: {ret.get('content', '')[:20]}...)")
                
    elif node_type == "LoopNode":
        print(f"{indent}  Index Var: {node.get('index_var')}")
        for child in node.get("body", []):
            print_linked_node_recursive(child, indent_level + 2)
            
    elif node_type == "ConditionNode":
        for idx, branch in enumerate(node.get("branches", [])):
            print(f"{indent}  Branch {idx}:")
            print(f"{indent}    Condition: {branch.get('condition')}")
            for child in branch.get("body", []):
                print_linked_node_recursive(child, indent_level + 3)


def link_project_function_calls(abstracted_project_functions_list):
    """
    プロジェクト全体のIRに対し、ハッシュマップを用いて関数間の往復参照リンクを構築・内包させるメインエントリポイント関数。
    """
    # 1. 探索用マップを構築
    function_map = build_function_lookup_map(abstracted_project_functions_list)
    
    # 2. 全関数を走査してリンクを解決
    for func_info in abstracted_project_functions_list:
        abstract_nodes = func_info.get("abstract_nodes", [])
        traverse_and_resolve_links_recursive(abstract_nodes, function_map)

    print_linked_ir_project_data(abstracted_project_functions_list)
    return abstracted_project_functions_list






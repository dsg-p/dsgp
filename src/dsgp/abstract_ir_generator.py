import dsgp.load_lib as load_lib

def convert_statements_to_nodes(statements_list, file_path):
    """
    ステートメントリスト全体を直列走査する主エントリポイント関数。
    各ノードへファイルパス情報をリレーするため、引数にfile_pathを追加。
    """
    abstract_nodes = []
    idx = 0
    length = len(statements_list)
    
    while idx < length:
        current_st = statements_list[idx]
        st_type = current_st.get("type")
        content_str = current_st.get("content", "").strip()
        
        # if文を検知した場合、結合処理の専門関数へとインデックス制御とfile_pathを委託
        if st_type == "control" and content_str.startswith("if"):
            condition_node, next_idx = combine_if_else_conditional_chain(statements_list, idx, file_path)
            if condition_node:
                abstract_nodes.append(condition_node)
            idx = next_idx
            continue
            
        # if文以外のすべての文は直接中央ディスパッチャへfile_pathと共に委託
        else:
            abstract_node = dispatch_statement_to_node(current_st, file_path)
            if abstract_node:
                abstract_nodes.append(abstract_node)
                
        idx += 1
    
    return abstract_nodes



def combine_if_else_conditional_chain(statements_list, current_idx, file_path):
    """
    if文の直後に連続するelse/else ifの範囲をルックアヘッドによって特定し、
    単一のConditionNodeに対してすべてのブランチを直列に統合・結合する関数。
    各ブランチの下層ノードへfile_pathをリレーするため、引数を拡張。
    """
    length = len(statements_list)
    if current_idx >= length:
        return None, current_idx
        
    # 初段のif文を中央ディスパッチャを介して解析し、ConditionNodeの骨格を生成
    first_st = statements_list[current_idx]
    base_condition_node = dispatch_statement_to_node(first_st, file_path)
    
    next_idx = current_idx + 1
    
    # 直後に連続するelse/else ifをルックアヘッドして範囲特定と結合を行う
    while next_idx < length:
        next_st = statements_list[next_idx]
        next_content = next_st.get("content", "").strip()
        
        if next_st.get("type") == "control" and next_content.startswith("else"):
            parsed_branch_node = dispatch_statement_to_node(next_st, file_path)
            if parsed_branch_node and "branches" in parsed_branch_node:
                base_condition_node["branches"].extend(parsed_branch_node["branches"])
            next_idx += 1
        else:
            break
            
    return base_condition_node, next_idx



def dispatch_statement_to_node(statement_dict, file_path):
    """
    ステートメントのタイプやキーワードを判別し、それぞれの構文解析を専門とする
    個別関数へとfile_pathを伴って処理を振り分ける中央ディスパッチャ関数。
    """
    st_type = statement_dict.get("type")
    content_str = statement_dict.get("content", "").strip()
    
    if st_type == "control":
        if (content_str.startswith("if") or 
            content_str.startswith("else") or 
            content_str.startswith("switch")):
            return parse_to_condition_node(statement_dict, file_path)
            
        elif content_str.startswith("for") or content_str.startswith("while"):
            return parse_to_loop_node(statement_dict, file_path)
            
    return parse_to_action_node(statement_dict, file_path)



def parse_to_condition_node(statement_dict, file_path):
    """
    分岐構文（if, else, switch）の文字列解析を専門に行い、
    C言語の属性を剥ぎ取ったConditionNodeを生成する関数
    """
    content_str = statement_dict.get("content", "").strip()
    children = statement_dict.get("children", [])
    
    abstract_children = []
    if children:
        abstract_children = convert_statements_to_nodes(children, file_path)
        
    condition_text = "else"
    
    if content_str.startswith("switch"):
        start_paren = content_str.find("(")
        if start_paren != -1:
            paren_count = 0
            end_paren = -1
            for i in range(start_paren, len(content_str)):
                if content_str[i] == '(':
                    paren_count += 1
                elif content_str[i] == ')':
                    paren_count -= 1
                    if paren_count == 0:
                        end_paren = i
                        break
            if end_paren != -1:
                condition_text = content_str[start_paren + 1:end_paren].strip()
                
        node = {
            "node_type": "ConditionNode",
            "file_path": file_path,
            "branches": [
                {
                    "condition": f"switch ({condition_text})",
                    "body": abstract_children
                }
            ]
        }
        if "comment" in statement_dict:
            node["comment"] = statement_dict["comment"]
        return node
        
    if "if" in content_str:
        start_paren = content_str.find("(")
        if start_paren != -1:
            paren_count = 0
            end_paren = -1
            for i in range(start_paren, len(content_str)):
                if content_str[i] == '(':
                    paren_count += 1
                elif content_str[i] == ')':
                    paren_count -= 1
                    if paren_count == 0:
                        end_paren = i
                        break
            if end_paren != -1:
                condition_text = content_str[start_paren + 1:end_paren].strip()
                
    node = {
        "node_type": "ConditionNode",
        "file_path": file_path,
        "branches": [
            {
                "condition": condition_text,
                "body": abstract_children
            }
        ]
    }
    if "comment" in statement_dict:
        node["comment"] = statement_dict["comment"]
    return node





def parse_to_loop_node(statement_dict, file_path):
    """
    反復構文（for, while）の文字列解析を行い、範囲情報を抽象化したLoopNodeを生成する関数。
    不要な分解前の生コード全体文字列は破棄し、パラメータと子ノードのみを精製する。
    """
    content_str = statement_dict.get("content", "").strip()
    children = statement_dict.get("children", [])
    
    abstract_children = []
    if children:
        abstract_children = convert_statements_to_nodes(children, file_path)
        
    index_var = "unknown"
    start_val = "unknown"
    end_val = "unknown"
    
    if content_str.startswith("for"):
        start_paren = content_str.find("(")
        end_paren = content_str.find(")")
        if start_paren != -1 and end_paren != -1:
            for_expr = content_str[start_paren + 1:end_paren].strip()
            parts = for_expr.split(";")
            if len(parts) >= 2:
                init_match = load_lib.re.search(r'(?:\w+\s+)?(\w+)\s*=\s*([^;]+)', parts[0])
                if init_match:
                    index_var = init_match.group(1).strip()
                    start_val = init_match.group(2).strip()
                    
                cond_match = load_lib.re.search(r'<\s*([^;]+)', parts[1])
                if cond_match:
                    end_val = f"{cond_match.group(1).strip()} - 1"
                else:
                    cond_match_le = load_lib.re.search(r'<=\s*([^;]+)', parts[1])
                    if cond_match_le:
                        end_val = cond_match_le.group(1).strip()
                        
    elif content_str.startswith("while"):
        start_paren = content_str.find("(")
        end_paren = content_str.rfind(")")
        if start_paren != -1 and end_paren != -1:
            start_val = "0"
            end_val = content_str[start_paren + 1:end_paren].strip()
            index_var = "condition"
            
    node = {
        "node_type": "LoopNode",
        "index_var": index_var,
        "start": start_val,
        "end": end_val,
        "file_path": file_path,
        "body": abstract_children
    }
    
    if "comment" in statement_dict:
        node["comment"] = statement_dict["comment"]
        
    return node




def parse_to_action_node(statement_dict, file_path):
    """
    制御構文以外のステートメント（関数呼び出し、return、break/continue、その他）を
    ActionNodeへとマッピングし、逆引き用のfile_pathを付与してクリーンに抽象化する関数。
    """
    st_type = statement_dict.get("type")
    content_str = statement_dict.get("content", "").strip()
    
    action_map = {
        "function_call": "call",
        "return": "return",
        "loop_end": "loop_control",
        "label": "label",
        "other": "statement"
    }
    
    node = {
        "node_type": "ActionNode",
        "action_type": action_map.get(st_type, "statement"),
        "content": content_str,
        "file_path": file_path
    }
    
    if "comment" in statement_dict:
        node["comment"] = statement_dict["comment"]
        
    return node




def print_abstract_ir_project_data(parsed_functions_list):
    """
    抽象中間表現（IR）ノードが追加されたプロジェクト全体の関数リストを走査し、
    ネストされた階層構造（AST）をインデント付きでデバッグ用にコンソールへ出力する関数。
    """
    print("\n--- abstract_ir_generator ------------------")
    for func_info in parsed_functions_list:
        func_name = func_info.get("name", "unknown")
        file_path = func_info.get("file_path", "unknown")
        
        print(f"--- Function: {func_name} ({file_path}) ---")
        abstract_nodes = func_info.get("abstract_nodes", [])
        
        for node in abstract_nodes:
            print_node_recursive(node, indent_level=1)


def print_node_recursive(node, indent_level):
    """
    個々の抽象中間表現（IR）ノードの内容を出力し、
    制御構文ノードの場合は内部の子ノードリスト（body）を再帰的に走査して出力する補助関数。
    """
    indent = "  " * indent_level
    node_type = node.get("node_type", "unknown")
    
    print(f"{indent}Node Type: {node_type}")
    
    # 処理系ノード（ActionNode）の個別情報の出力
    if node_type == "ActionNode":
        print(f"{indent}  Action Type: {node.get('action_type')}")
        print(f"{indent}  Content: {node.get('content')}")
        
    # 反復構文ノード（LoopNode）のパラメータ出力と内部ボディの再帰走査
    elif node_type == "LoopNode":
        print(f"{indent}  Index Var: {node.get('index_var')}")
        print(f"{indent}  Range: {node.get('start')} -> {node.get('end')}")
        
        body_nodes = node.get("body", [])
        if body_nodes:
            print(f"{indent}  Body:")
            for child in body_nodes:
                print_node_recursive(child, indent_level + 2)
                
    # 分岐構文ノード（ConditionNode）のパラメータ出力と各ブランチ内部ボディの再帰走査
    elif node_type == "ConditionNode":
        branches = node.get("branches", [])
        for idx, branch in enumerate(branches):
            print(f"{indent}  Branch {idx}:")
            print(f"{indent}    Condition: {branch.get('condition')}")
            
            body_nodes = branch.get("body", [])
            if body_nodes:
                print(f"{indent}    Body:")
                for child in body_nodes:
                    print_node_recursive(child, indent_level + 3)




def generate_project_abstract_ir(all_project_data):
    """
    プロジェクト全体の多次元辞書データを直列に走査し、
    ファイルパスの逆引き情報を持った関数オブジェクトのリストへと
    データ構造を完全に組み替えて抽象中間表現（IR）を生成するトップエントリポイント関数。
    """
    abstracted_project_functions_list = []
    
    # 第1次元：ファイルパスをキーとする辞書からパスと関数辞書を展開
    for file_path, functions_dict in all_project_data.items():
        
        # 第2次元：関数名をキーとする辞書から関数名とステートメントのリストを展開
        for func_name, statements_list in functions_dict.items():
            
            # 第3次元：ステートメントのリストを抽象IRノードの直列リストへ変換委託
            # 逆引きを可能とするため、対象のファイルパスを引数として確実にリレーする
            abstract_nodes = convert_statements_to_nodes(statements_list, file_path)
            
            # 1つの関数を一元管理するクリーンな関数オブジェクト（関数ノード）を構築
            func_info = {
                "name": func_name,
                "file_path": file_path,
                "abstract_nodes": abstract_nodes
            }
            
            abstracted_project_functions_list.append(func_info)
            
    # デバッグ用に、一元化された構造を安全にコンソールへ出力する関数へ委託
    print_abstract_ir_project_data(abstracted_project_functions_list)
    
    return abstracted_project_functions_list



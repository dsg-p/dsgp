import dsgp.load_lib as load_lib

def remove_comments(source_code):
    """
    C言語のソースコード文字列からブロックコメントおよび行コメントを
    単純に除去し、コメントを含まないコード文字列を返却する関数。
    """

    # ブロックコメント (/* ... */) の除去
    code_without_block = load_lib.re.sub(r'/\*.*?\*/', '', source_code, flags=load_lib.re.DOTALL)
    # 行コメント (// ...) の除去
    clean_code = load_lib.re.sub(r'//.*', '', code_without_block)
    return clean_code


def replace_block_comment_match(match, comment_store, counter_list):
    """
    正規表現でマッチしたブロックコメント1件を専用のマーカー文字列へ置換し、
    そのマーカーとコメント本文の対応をcomment_storeへ登録する関数。
    """

    comment_text = match.group(1).strip()
    comment_id = counter_list[0]
    counter_list[0] += 1
    marker = f"__COMMENT_ID_{comment_id}__"
    comment_store[marker] = comment_text
    return f" {marker} "


def replace_line_comment_match(match, comment_store, counter_list):
    """
    正規表現でマッチした行コメント1件を専用のマーカー文字列へ置換し、
    そのマーカーとコメント本文の対応をcomment_storeへ登録する関数。
    """

    comment_text = match.group(1).strip()
    comment_id = counter_list[0]
    counter_list[0] += 1
    marker = f"__COMMENT_ID_{comment_id}__"
    comment_store[marker] = comment_text
    return f" {marker}\n"


def extract_comment_from_statement(statement_str, comment_store):
    """
    ステートメント文字列中に含まれるコメントマーカーを検出し、
    対応するコメント本文をcomment_storeから引き当てて連結・返却する関数。
    """

    if not statement_str or not comment_store:
        return ""

    matched_comments = []
    pattern = r'__COMMENT_ID_\d+__'
    matches = load_lib.re.findall(pattern, statement_str)

    for marker in matches:
        if marker in comment_store:
            matched_comments.append(comment_store[marker])

    return "\\n".join(f"// {comment}" for comment in matched_comments)


def extract_and_mark_comments(source_code):
    """
    ソースコード全体を走査し、ブロックコメントおよび行コメントを
    マーカー文字列へ一括置換した上で、マーカーとコメント本文の対応表を構築する関数。
    """

    comment_store = {}
    counter_list = [0]

    marked_code = load_lib.re.sub(
        r'/\*(.*?)\*/',
        lambda m: replace_block_comment_match(m, comment_store, counter_list),
        source_code,
        flags=load_lib.re.DOTALL
    )

    marked_code = load_lib.re.sub(
        r'//(.*?)$',
        lambda m: replace_line_comment_match(m, comment_store, counter_list),
        marked_code,
        flags=load_lib.re.MULTILINE
    )
    return marked_code, comment_store


def fold_source_code_to_single_line(clean_code):
    """
    文字列・文字リテラルの内容を保護しながら、
    ソースコード全体を改行やインデントを持たない単一行の文字列へ折りたたむ関数。
    """

    result = []
    in_string = False
    in_char = False
    escape = False
    prev_was_space = False
    
    length = len(clean_code)
    idx = 0
    
    while idx < length:
        char = clean_code[idx]
        
        # プリプロセッサ指令 (# から始まる行) の保護ロジック
        if not in_string and not in_char and char == '#':
            line_end = clean_code.find('\n', idx)
            if line_end == -1:
                line_end = length
            result.append(clean_code[idx:line_end].strip() + '\n')
            idx = line_end + 1
            prev_was_space = False
            continue

        # エスケープシーケンスの判定
        if escape:
            result.append(char)
            escape = False
            idx += 1
            continue

        if char == '\\':
            result.append(char)
            escape = True
            idx += 1
            continue

        # 文字列リテラル (") の開始・終了判定
        if char == '"' and not in_char:
            in_string = not in_string
            result.append(char)
            prev_was_space = False
            idx += 1
            continue

        # 文字リテラル (') の開始・終了判定
        if char == "'" and not in_string:
            in_char = not in_char
            result.append(char)
            prev_was_space = False
            idx += 1
            continue

        # リテラル内部の文字はそのまま無条件で保持
        if in_string or in_char:
            result.append(char)
            prev_was_space = False
            idx += 1
            continue

        # リテラル外部の改行・タブ・連続空白を単一の半角スペースに折りたたむ
        if char.isspace():
            if not prev_was_space:
                result.append(' ')
                prev_was_space = True
        else:
            result.append(char)
            prev_was_space = False

        idx += 1

    return "".join(result).strip()


def normalize_braces_and_parentheses(folded_code):
    """
    折りたたまれたコード文字列に対し、丸括弧・中括弧・セミコロンの
    周辺に存在する不要な連続スペースを整形し、表記を均一化する関数。
    """

    # 括弧の内側および周辺の不要な連続スペースを均一に整形する
    normalized = load_lib.re.sub(r'\(\s+', '(', folded_code)
    normalized = load_lib.re.sub(r'\s+\)', ')', normalized)
    normalized = load_lib.re.sub(r'\{\s+', '{ ', normalized)
    normalized = load_lib.re.sub(r'\s+\}', ' }', normalized)
    normalized = load_lib.re.sub(r';\s*', '; ', normalized)
    return normalized.strip()


def find_function_definitions(clean_code):
    """
    折りたたまれたコード文字列を走査し、トップレベルに存在する
    関数定義（関数名とその内部コード本体）のペアを一覧として抽出する関数。
    """

    function_definitions = []
    
    # 戻り値の型、関数名、引数リストのパターンを定義
    # 関数内部の制御構文（for, if等）への誤反応を防ぐため、ネスト解析と併用する
    pattern = load_lib.re.compile(r'([\w\s\*]+?)\s+(\w+)\s*\((.*?)\)\s*')
    
    idx = 0
    length = len(clean_code)
    
    while idx < length:
        # C言語のトップレベル（中括弧の外側、ネスト深さ0）でのみ関数定義を探索する
        match = pattern.match(clean_code, idx)
        if match:
            # マッチした直後に中括弧 '{' が始まるか、空白・改行を挟んで始まるかを確認
            after_match_idx = match.end()
            # 空白や改行をスキップ
            while after_match_idx < length and clean_code[after_match_idx].isspace():
                after_match_idx += 1
                
            if after_match_idx < length and clean_code[after_match_idx] == '{':
                func_name = match.group(2)
                start_brace_idx = after_match_idx
                
                # 中括弧のペアをカウントして関数の実体ブロックの終端範囲を特定
                brace_count = 0
                scan_idx = start_brace_idx
                
                while scan_idx < length:
                    char = clean_code[scan_idx]
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            break
                    scan_idx += 1
                
                # 開始中括弧から終了中括弧までの関数内部の文字列を切り出す
                func_body = clean_code[start_brace_idx:scan_idx + 1]
                function_definitions.append((func_name, func_body))
                
                # インデックスを関数の終端まで進める
                idx = scan_idx + 1
                continue
                
        idx += 1
        
    return function_definitions


def find_control_block_end(body_content, start_idx):
    """
    制御構文ブロック全体の終了位置をインデックスとして特定する関数。
    開始中括弧が存在しない単一ステートメントの場合は、
    最初に現れるセミコロンの位置を正確な終端として返却する。
    """
    idx = start_idx
    length = len(body_content)
    
    # 制御構文のキーワード部分（for, if, else 等）をスキップ
    while idx < length and body_content[idx].isalpha():
        idx += 1
        
    # キーワードの直後に if が続くケース（else if構文など）への対応
    while idx < length:
        while idx < length and body_content[idx].isspace():
            idx += 1
        if idx < length and body_content.startswith("if", idx):
            idx += 2
        else:
            break
            
    # 空白をスキップして、丸括弧または直接中括弧が始まるかを確認
    while idx < length and body_content[idx].isspace():
        idx += 1
        
    # 条件式の丸括弧がある場合はそのペアをスキップ
    if idx < length and body_content[idx] == '(':
        paren_count = 0
        while idx < length:
            if body_content[idx] == '(':
                paren_count += 1
            elif body_content[idx] == ')':
                paren_count -= 1
                if paren_count == 0:
                    idx += 1
                    break
            idx += 1
            
    # 開始中括弧 '{' までの空白をスキップ
    while idx < length and body_content[idx].isspace():
        idx += 1
        
    # 境界条件：開始中括弧が存在する場合（通常のブロック記述）
    if idx < length and body_content[idx] == '{':
        brace_count = 0
        while idx < length:
            if body_content[idx] == '{':
                brace_count += 1
            elif body_content[idx] == '}':
                brace_count -= 1
                if brace_count == 0:
                    return idx
            idx += 1
        return length - 1
        
    # 境界条件：開始中括弧が存在しない場合（中括弧のない単一ステートメント）
    # 最初に現れるセミコロン ';' の位置を、この制御ブロックの正確な終端インデックスとして返却する
    while idx < length:
        if body_content[idx] == ';':
            return idx
        idx += 1
        
    return length - 1



def classify_statement_type(statement_str):
    """
    切り出されたステートメント文字列のC言語としての構文特徴を解析し、
    typeとcontentを持つ辞書オブジェクトを返却する補助関数。
    """
    # 1. ラベル文の判定
    if statement_str.endswith(':'):
        return {
            "type": "label",
            "content": statement_str
        }

    # 2. リターン文の判定
    if statement_str.startswith("return") and (len(statement_str) == 6 or statement_str[6].isspace() or statement_str[6] == ';'):
        return {
            "type": "return",
            "content": statement_str
        }
        
    # 3. ループ制御切断・継続文の判定
    if statement_str.startswith("break") and (len(statement_str) == 5 or statement_str[5].isspace() or statement_str[5] == ';'):
        return {
            "type": "loop_end",
            "content": statement_str
        }
    if statement_str.startswith("continue") and (len(statement_str) == 8 or statement_str[8].isspace() or statement_str[8] == ';'):
        return {
            "type": "loop_end",
            "content": statement_str
        }
        
    # 4. 関数呼び出しの判定
    # 制御構文のキーワード等を除外し、代入文の右辺にあるケースも含めて丸括弧を伴う関数呼び出しを検知
    if "(" in statement_str:
        match = load_lib.re.search(r'\b(?!(?:return|break|continue|if|for|while|switch|else)\b)\w+\s*\(', statement_str)
        if match:
            return {
                "type": "function_call",
                "content": statement_str
            }
            
    # 5. 上記のいずれにも該当しない場合はその他（変数宣言・代入文など）
    return {
        "type": "other",
        "content": statement_str
    }


def extract_and_attach_comment(stmt_dict, raw_statement_str, comment_store):
    """
    分類済みのステートメント辞書に対し、対応するコメント本文が存在すれば
    commentキーとして付与し、そのステートメント辞書を返却する関数。
    """

    if not stmt_dict:
        return stmt_dict

    comment_text = extract_comment_from_statement(raw_statement_str, comment_store)
    if comment_text:
        stmt_dict["comment"] = comment_text

    return stmt_dict


def parse_control_statement_block(body_content, idx, current_statement, comment_store):
    """
    制御構文の開始位置から終端位置までを特定し、
    直前に溜まっていた前置ステートメントと、制御構文自体のステートメントを
    それぞれ構築して返却する関数。
    """

    prefix_stmt = None
    if current_statement:
        prefix = "".join(current_statement).strip()
        if prefix:
            raw_dict = classify_statement_type(prefix)
            prefix_stmt = extract_and_attach_comment(raw_dict, prefix, comment_store)

    end_brace_idx = find_control_block_end(body_content, idx)
    control_block_str = body_content[idx:end_brace_idx + 1].strip()

    ctrl_dict = {
        "type": "control",
        "content": control_block_str
    }

    start_brace = control_block_str.find("{")
    end_brace = control_block_str.rfind("}")
    if start_brace != -1 and end_brace != -1 and start_brace < end_brace:
        children_str = control_block_str[start_brace + 1:end_brace].strip()
        if children_str:
            ctrl_dict["children"] = parse_individual_statements(children_str, comment_store)

    ctrl_stmt = extract_and_attach_comment(ctrl_dict, control_block_str, comment_store)

    return prefix_stmt, ctrl_stmt, end_brace_idx + 1

def try_parse_label_statement(current_statement, comment_store):
    """
    コロンで終わる文字列がC言語のラベル文として妥当であるかを判定し、
    妥当であればステートメント辞書を構築して返却する関数。
    """

    statement_str = "".join(current_statement).strip()
    label_name = statement_str[:-1].strip()

    if label_name and all(c.isalnum() or c == '_' for c in label_name):
        if label_name != "default" and not label_name.startswith("case") and "?" not in "".join(current_statement):
            raw_dict = classify_statement_type(statement_str)
            return extract_and_attach_comment(raw_dict, statement_str, comment_store)

    return None


def parse_individual_statements(func_body, comment_store=None):
    """
    関数本体の文字列を先頭から走査し、制御構文・ラベル・
    セミコロン区切りの各ステートメントへ1つずつ分解してリスト化する関数。
    """

    if comment_store is None:
        comment_store = {}

    statements = []
    current_statement = []
    
    # 関数自体の開始中括弧 '{' と終了中括弧 '}' の中身だけをスキャン対象とする
    body_content = func_body.strip()
    if body_content.startswith('{') and body_content.endswith('}'):
        body_content = body_content[1:-1].strip()
        
    idx = 0
    length = len(body_content)
    control_keywords = ["for", "if", "while", "switch", "else"]
    
    while idx < length:
        # 現在の位置から制御構文キーワードが始まっているか確認
        is_control = False
        for kw in control_keywords:
            if body_content.startswith(kw, idx):
                next_char_idx = idx + len(kw)
                if next_char_idx < length and (body_content[next_char_idx].isspace() or body_content[next_char_idx] == '(' or body_content[next_char_idx] == '{'):
                    is_control = True
                    break
                    
        if is_control:
            prefix_stmt, ctrl_stmt, next_idx = parse_control_statement_block(
                body_content, idx, current_statement, comment_store
            )
            if prefix_stmt:
                statements.append(prefix_stmt)
            statements.append(ctrl_stmt)
            current_statement = []
            idx = next_idx
            continue
            
        char = body_content[idx]
        current_statement.append(char)
        
        # コロンによるラベル文の判定
        if char == ':':
            # 末尾のコロンを除いた識別子部分を抽出
            # C言語の有効な識別子（英数字・アンダースコア）のみで構成されているか判定
            # 三項演算子の「?」や、switch文の「case」「default」を除外する安全弁
            label_stmt = try_parse_label_statement(current_statement, comment_store)
            if label_stmt:
                statements.append(label_stmt)
                current_statement = []
                idx += 1
                continue
        
        if char == ';':
            statement_str = "".join(current_statement).strip()
            if statement_str:
                raw_dict = classify_statement_type(statement_str)
                stmt_dict = extract_and_attach_comment(raw_dict, statement_str, comment_store)
                statements.append(stmt_dict)
            current_statement = []
            
        idx += 1
        
    if current_statement:
        remaining = "".join(current_statement).strip()
        if remaining:
            raw_dict = classify_statement_type(remaining)
            stmt_dict = extract_and_attach_comment(raw_dict, remaining, comment_store)
            statements.append(stmt_dict)
            
    return statements



def print_parsed_project_data(all_project_data):
    """
    プロジェクト全体の解析結果（ファイル・関数・ステートメントの階層構造）を
    デバッグ用にコンソールへ出力するエントリポイント関数。
    """

    print("\n--- research_func_in_file ------------------")
    # 辞書データの1次元目（ファイルパス）と2次元目（関数名）を走査して外枠を出力する
    for file_path, functions_dict in all_project_data.items():
        print(f"[File]: {file_path}")
        
        for func_name, statements_list in functions_dict.items():
            print(f"  [Function]: {func_name}")
            
            # 各関数内部の処理リスト（3次元目）を走査
            for idx, statement_dict in enumerate(statements_list):
                print(f"    - 処理 {idx} つ目:")
                # 階層ネスト出力専門の部品関数を呼び出し、初期インデントレベル（3）を指定して委譲
                print_statement_node_recursive(statement_dict, indent_level=3)
        print("\n")

def print_statement_node_recursive(statement_dict, indent_level):
    """
    単一のステートメント辞書をインデント付きで出力し、
    childrenが存在する場合は内包処理を再帰的に出力する補助関数。
    """

    # インデントレベルに応じた空白文字列を動的に生成（インデント1につき半角スペース4つ）
    base_indent = " " * (indent_level * 4)
    child_indent = " " * ((indent_level + 1) * 4)
    
    # 処理のタイプに応じた視覚的識別子（メタ情報）を決定
    st_type = statement_dict.get("type", "other")
    type_label = f"[{st_type.upper()}]"
    
    # ステートメントのコード内容（content）を出力
    print(f"{base_indent}{type_label}")
    print(f"{child_indent}{statement_dict.get('content', '')}")
    
    # "children"キーが存在し、かつ内部に下層の処理リストが格納されているかを判定
    children_list = statement_dict.get("children")
    if children_list and isinstance(children_list, list):
        # 下層の子供たちの要素を走査
        for c_idx, child_dict in enumerate(children_list):
            print(f"{child_indent}  * 内包処理 {c_idx} つ目:")
            # インデントレベルを+1加算して、自律的に下層の出力処理を反復呼び出し（再帰）する
            print_statement_node_recursive(child_dict, indent_level=indent_level + 2)


def split_control_header_and_body(statement_str):
    """
    中括弧のない制御構文の文字列から、制御ヘッダーと実行文のボディを分離する関数。
    例: 'else if (cond) stmt;' -> ('else if (cond)', 'stmt;')
    """
    length = len(statement_str)
    idx = 0
    
    # 制御構文の最初のキーワード（if, else, for, whileなど）をスキップ
    while idx < length and statement_str[idx].isalpha():
        idx += 1
        
    # キーワードの直後に if が続くケース（else if 構文など）への対応
    while idx < length:
        while idx < length and statement_str[idx].isspace():
            idx += 1
        if idx < length and statement_str.startswith("if", idx):
            idx += 2
        else:
            break
            
    # キーワード群と条件式の間の空白をスキップ
    while idx < length and statement_str[idx].isspace():
        idx += 1
        
    # 条件式の丸括弧が存在する場合は、ペアカウントを用いてその範囲を完全にスキップ
    if idx < length and statement_str[idx] == '(':
        paren_count = 0
        while idx < length:
            if statement_str[idx] == '(':
                paren_count += 1
            elif statement_str[idx] == ')':
                paren_count -= 1
                if paren_count == 0:
                    idx += 1
                    break
            idx += 1
            
    # 条件式終了後から、実際の単一実行文が始まるまでの空白をスキップ
    while idx < length and statement_str[idx].isspace():
        idx += 1
        
    # 算出された境界インデックスを用いて、ヘッダーとボディを完全に分離
    header_str = statement_str[:idx].strip()
    body_str = statement_str[idx:].strip()
    
    return header_str, body_str


def normalize_single_statement_block(header_str, body_str):
    """
    分離されたヘッダーと単一実行文のボディを受け取り、
    ボディを中括弧で物理的に包み込んだ完全なブロック文字列として再構築する関数。
    """
    if not body_str:
        return f"{header_str} {{}}"
        
    return f"{header_str} {{ {body_str} }}"


def parse_control_content_recursive(control_content, comment_store):
    """
    制御構文ブロックの内部を解析し、ネストされた制御構造を再帰的に解体する関数。
    中括弧のない単一ステートメントは、物理的に中括弧を追加して文字列を再構築する。
    再構築された正規化文字列と、内包処理リストのタプルを返却する。
    """
    content_str = control_content.strip()
    
    # 制御構文のヘッダー（キーワードや丸括弧条件式）の終わりと、開始中括弧の位置を探索
    start_brace_idx = content_str.find('{')
    
    # 1. 開始中括弧が存在しない場合（中括弧のない単一ステートメントの救済）
    if start_brace_idx == -1:
        # 既存関数を用いてヘッダーとボディを安全に分離
        header_str, body_str = split_control_header_and_body(content_str)
        
        # 既存関数を用いて中括弧を物理的に付与した正規化文字列を生成
        normalized_content = normalize_single_statement_block(header_str, body_str)
        
        if not body_str:
            return [], normalized_content
            
        # 抽出フェーズにおいてあえて物理的に中括弧で囲み、すべての制御構文が中括弧ブロックを伴う前提を保証する
        wrapped_body = f"{{{body_str}}}"
        
        # 関数自体の開始中括弧と終了中括弧の中身だけをスキャン対象とするロジックと同期させ、
        # 物理的に追加した中括弧の中身の単一文を抽出し、さらにネストがあれば再帰解体する
        internal_statements = parse_individual_statements(wrapped_body, comment_store)
        
        for item in internal_statements:
            if item.get("type") == "control":
                child_statements, child_normalized_content = parse_control_content_recursive(item.get("content", ""), comment_store)
                item["children"] = child_statements
                item["content"] = child_normalized_content
                
        return internal_statements, normalized_content
        
    # 2. 開始中括弧が存在する場合（通常の中括弧ブロック記述）
    else:
        end_brace_idx = content_str.rfind('}')
        if end_brace_idx == -1 or start_brace_idx >= end_brace_idx:
            return [], content_str
            
        # 既存の完成された文字スキャン関数に投入し、下層の処理として一次分解する
        inner_body = content_str[start_brace_idx + 1:end_brace_idx].strip()
        if not inner_body:
            return [], content_str
            
        internal_statements = parse_individual_statements(content_str[start_brace_idx:end_brace_idx + 1], comment_store)
        
    # 切り出された内部処理リストを走査し、さらにネストされたcontrolブロックがあれば再帰的に解体する
    for item in internal_statements:
        if item.get("type") == "control":
            child_statements, child_normalized_content = parse_control_content_recursive(item.get("content", ""), comment_store)
            item["children"] = child_statements
            item["content"] = child_normalized_content
            
    return internal_statements, content_str



def deep_parse_control_blocks(all_project_data, file_comment_store_map):
    """
    プロジェクト全体の3次元辞書データを走査し、
    各関数のステートメントリスト内の制御構文内部ブロックを再帰的に解体・抽象化する関数。
    中括弧が補完された正規化文字列を受け取り、親ノードのcontentを上書き更新する。
    """
    for file_path, functions_dict in all_project_data.items():
        comment_store = file_comment_store_map.get(file_path, {})
        for func_name, statements_list in functions_dict.items():
            for statement in statements_list:
                if statement.get("type") == "control":
                    content_str = statement.get("content", "")
                    
                    child_statements, normalized_content = parse_control_content_recursive(content_str, comment_store)
                    
                    statement["children"] = child_statements
                    statement["content"] = normalized_content
                    
    return all_project_data


def extract_functions_from_files(c_file_paths, log_file_path="duplicate_functions.log"):
    """
    指定された複数のCファイルを順に読み込み、コメント抽出・整形・
    関数定義抽出・重複検知・制御構文の深層解体までを一括して行い、
    プロジェクト全体の解析データを構築するトップエントリポイント関数。
    """

    all_project_data = {}
    seen_functions = {}
    duplicated_func_names = set()
    file_comment_store_map = {}
    
    # ログファイルの初期化（新規作成・上書きオープン）
    with open(log_file_path, "w", encoding="utf-8") as log_file:
        log_file.write("=== DUPLICATE FUNCTION DEFINITIONS LOG ===\n\n")
        
        for file_path in c_file_paths:
            with open(file_path, "r", encoding="utf-8") as f:
                source_code = f.read()
                
            # コメントの抽出とマーカー置換前処理の実行
            clean_code, comment_store = extract_and_mark_comments(source_code)
            file_comment_store_map[file_path] = comment_store
            
            # 単一行化（1次元化）前処理を順番に適用
            clean_code = fold_source_code_to_single_line(clean_code)
            clean_code = normalize_braces_and_parentheses(clean_code)
            
            # ファイル内に存在する関数定義（関数名と関数内部のコード体）のペアを取得
            function_definitions = find_function_definitions(clean_code)
            
            all_project_data[file_path] = {}
            
            for func_name, func_body in function_definitions:
                # 同名関数が既に登録されている場合は重複としてログに出力し、最初の定義を優先採用
                if func_name in seen_functions:
                    duplicated_func_names.add(func_name)
                    original_path = seen_functions[func_name]
                    
                    # ログファイルへの記録
                    log_file.write(f"[DUPLICATE DETECTED] Function: '{func_name}'\n")
                    log_file.write(f"  - Original Definition : {original_path}\n")
                    log_file.write(f"  - Duplicate Definition: {file_path}\n\n")
                    continue
                    
                seen_functions[func_name] = file_path
                statements = parse_individual_statements(func_body, comment_store)
                
                # 末尾に return が存在しない場合の自動補完処理（データ正規化）
                if not statements or statements[-1].get("type") != "return":
                    statements.append({
                        "type": "return",
                        "content": "return;"
                    })
                
                all_project_data[file_path][func_name] = statements
                
    # 重複が検知された関数に対して、定義ステートメントの先頭に識別ノードを挿入
    for file_path, funcs in all_project_data.items():
        for func_name, statements in funcs.items():
            if func_name in duplicated_func_names:
                statements.insert(0, {
                    "type": "label",
                    "content": "__DUPLICATED__"
                })
                
    # 直列的な後処理として、controlブロックの深層解体を実行する
    all_project_data = deep_parse_control_blocks(all_project_data, file_comment_store_map)
    
    print_parsed_project_data(all_project_data)
    return all_project_data





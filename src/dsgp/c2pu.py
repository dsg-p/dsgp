import dsgp.load_lib as load_lib


def c2pu(
    target_directory="../cdir",
    output_file_path="output.pu",
    duplicate_log_file="duplicate_functions.log",
    entry_func_name="main"
):
    """
    C言語ソースコードを解析し、PlantUMLシーケンス図を生成するメインAPI関数。
    """
    
    # 指定ディレクトリ以下のすべてのC言語ファイルパスを探索・取得
    c_file_list = load_lib.get_all_c_path.fetch_c_file_paths(target_directory)
    # 取得したファイル群から関数定義および制御構造のネスト関係を抽出
    parsed_functions_list = load_lib.research_c_func_in_file.extract_functions_from_files(
        c_file_list, duplicate_log_file
    )
    # 抽出データを言語非依存の抽象辞書オブジェクト（IR）へ変換
    abstracted_project_data = load_lib.abstract_ir_generator.generate_project_abstract_ir(
        parsed_functions_list
    )
    # 抽象化ノード間に関数ジャンプおよび復帰の参照リンクを付与
    abstracted_project_data = load_lib.abstract_ir_linkers.link_project_function_calls(
        abstracted_project_data
    )
    # 指定されたエントリポイント関数を起点として時系列に平坦化した実行スケジュール配列を生成
    scheduled_execution_list = load_lib.abstract_ir_scheduler.generate_execution_schedule(
        abstracted_project_data,
        entry_func_name
    )
    # 平坦化された時系列スケジュール構造からPlantUMLテキストファイルを1対1で機械的に生成
    load_lib.output_plant_uml.execute_plantuml_translation(
        scheduled_execution_list,
        abstracted_project_data,
        output_file_path,
        entry_func_name
    )

def cli_args():
    """
    CLI引数の解析
    """
    parser = load_lib.argparse.ArgumentParser(
        description="Cソースコード解析およびPlantUMLシーケンス図生成ツール"
    )
    parser.add_argument(
        "-d", "--dir",
        type=str,
        default="../cdir",
        help="対象となるC言語ソースコードが格納されたディレクトリパス"
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default="output.pu",
        help="出力先となるPlantUMLシーケンス図ファイルのパス"
    )
    parser.add_argument(
        "-l", "--log",
        type=str,
        default="duplicate_functions.log",
        help="重複関数記録用ログファイルのパス"
    )
    parser.add_argument(
        "-e", "--entry",
        type=str,
        default="main",
        help="シーケンスの起点となるエントリポイント関数名"
    )
    return parser.parse_args()

def main():
    args = cli_args()
    c2pu(
        target_directory=args.dir,
        output_file_path=args.output,
        duplicate_log_file=args.log,
        entry_func_name=args.entry
    )


if __name__ == "__main__":
    main()
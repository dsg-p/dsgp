import dsgp.load_lib as load_lib

def fetch_c_file_paths(target_dir):
    """
    指定されたディレクトリ配下を再帰的に探索し、
    拡張子が.cであるすべてのファイルパスをリストとして取得する関数。
    """

    search_pattern = load_lib.os.path.join(target_dir, "**", "*.c")
    c_files = load_lib.glob.glob(search_pattern, recursive=True)
    return c_files
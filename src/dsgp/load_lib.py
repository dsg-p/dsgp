import argparse
import os
import glob
import re
import sys
import dsgp.get_all_c_path as get_all_c_path
import dsgp.research_c_func_in_file as research_c_func_in_file
import dsgp.abstract_ir_generator as abstract_ir_generator
import dsgp.abstract_ir_linkers as abstract_ir_linkers
import dsgp.abstract_ir_scheduler as abstract_ir_scheduler
import dsgp.output_plant_uml as output_plant_uml
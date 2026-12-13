"""Entrada para a campanha urbana. Sem argumentos só valida offline."""
from campanha import *
if __name__=='__main__':
 import runpy
 runpy.run_path(str(here/'campanha.py'),run_name='__main__')

"""One-time setup for Windows. Installs Python packages in a private folder and downloads the person-detection model."""
import hashlib,os,shutil,subprocess as sp,sys,urllib.request,venv
HOME=os.environ.get('BLURFIX_HOME',os.path.expanduser('~/.blurfix')); MODEL=os.path.join(HOME,'u2net_human_seg.onnx')
URL='https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2net_human_seg.onnx'
SHA='01eb6a29a5c4d8edb30b56adad9bb3a2a0535338e480724a213e0acfd2d1c73c'
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def main():
    if not (3,11)<=sys.version_info[:2]<=(3,14): sys.exit('Install Python 3.12 first:  winget install Python.Python.3.12')
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'): sys.exit('Install ffmpeg first, then open a new terminal:  winget install Gyan.FFmpeg')
    py=os.path.join(HOME,'v','Scripts' if os.name=='nt' else 'bin','python.exe' if os.name=='nt' else 'python'); have=os.path.isfile(MODEL) and sha(MODEL)==SHA
    if not have or not os.path.isfile(py):
        print('This downloads, into',HOME+':\n - opencv-python-headless, numpy and onnxruntime from pypi.org (about 100 MB)\n - u2net_human_seg.onnx from github.com/danielgatis/rembg (176 MB)')
        if '--yes' not in sys.argv and input('Continue? y/n: ').strip().lower()!='y': sys.exit('Stopped. Nothing was downloaded.')
    os.makedirs(HOME,exist_ok=True)
    if not os.path.isfile(py): venv.create(os.path.join(HOME,'v'),with_pip=True)
    ok=lambda:sp.run([py,'-c','import cv2,numpy,onnxruntime'],capture_output=True).returncode==0
    if not ok():
        sp.run([py,'-m','pip','install','opencv-python-headless<5','numpy'],check=True)
        if os.name!='nt' or sp.run([py,'-m','pip','install','onnxruntime-directml']).returncode or not ok():
            sp.run([py,'-m','pip','uninstall','-y','onnxruntime-directml'],capture_output=True); sp.run([py,'-m','pip','install','onnxruntime'],check=True)
        if not ok(): sys.exit('Packages did not load. Install the Microsoft Visual C++ Redistributable (x64), then run setup again.')
    if not have:
        print('Downloading the model...',flush=True); urllib.request.urlretrieve(URL,MODEL+'.part')
        if sha(MODEL+'.part')!=SHA: os.remove(MODEL+'.part'); sys.exit('The model download was damaged. Run setup again.')
        os.replace(MODEL+'.part',MODEL)
    print('Ready.')
main()

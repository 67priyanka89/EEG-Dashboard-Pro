from eeg.file_loader import get_file_info, load_eeg_file
from eeg.file_exporter import export_to_csv, export_to_edf, export_to_set

path = r"C:\Users\asus\Downloads\my_recording.set"   # <-- put YOUR real path here

info = get_file_info(path)
print(info)

data, channels, sfreq = load_eeg_file(path)

export_to_csv(data, channels, "test_export.csv")
export_to_edf(data, channels, sfreq, "test_export.edf")
export_to_set(data, channels, sfreq, "test_export.set")

print("Export complete — check your project folder for test_export.csv/.edf/.set/.fdt")

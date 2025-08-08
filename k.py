import asyncio
from telegram import Bot
import os
import subprocess
import glob  # لاستخدام glob لقراءة أسماء الأجزاء

# التوكين الخاص بالبوت
TOKEN = '7049868111:AAGJGB0nuAHQL_odGFr2gCQx00bMRNAOYS0'
bot = Bot(token=TOKEN)

# معرف المجموعة
chat_id = '-4772916658'

# مسار المجلد الذي يحتوي على الصور المعالجة
source_folder = '/workspaces/chatAir/waifu2x-ncnn-vulkan/build/processed_images'

# اسم ملف الأرشيف المراد إنشاؤه قبل التقسيم
archive_name = 'processed_images.tar.gz'

# اسم الأجزاء بعد التقسيم (البادئة)
part_prefix = 'processed_images.tar.gz.part_'

# الحد الأقصى لحجم كل جزء (بالبايت). 49 ميجابايت = 49 * 1024 * 1024 بايت.
# استخدم حجمًا أقل بقليل من 50 ميجابايت لضمان عدم تجاوز الحد الأقصى
max_part_size_bytes = 49 * 1024 * 1024 # 49 MB

# دالة لتنفيذ أمر خارجي
def run_command(command):
    try:
        print(f"Running command: {' '.join(command)}")
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        print("Command output:")
        print(result.stdout)
        if result.stderr:
            print("Command errors:")
            print(result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Command failed: {e}")
        print("Stderr:")
        print(e.stderr)
        print("Stdout:")
        print(e.stdout)
        return False
    except FileNotFoundError:
        print(f"Error: Command not found. Make sure tar and split are installed.")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

# دالة غير متزامنة لإرسال الملف إلى تليجرام
async def send_document_to_telegram(file_path):
    if not os.path.exists(file_path):
        print(f"Error: File '{file_path}' not found for sending.")
        return False # Return False on failure

    try:
        print(f"Sending file: {file_path}")
        with open(file_path, 'rb') as doc:
            # اسم الملف الظاهر في تليجرام
            display_filename = os.path.basename(file_path)
            message = await bot.send_document(chat_id=chat_id, document=doc, filename=display_filename)
            print(f"File {file_path} sent successfully! Message ID: {message.message_id}")
            # يمكنك حفظ معرف الرسالة هنا إذا أردت
            return True # Return True on success
    except Exception as e:
        print(f"Error sending file {file_path}: {e}")
        return False # Return False on failure

# الدالة الرئيسية لعملية الضغط والتقسيم والإرسال
async def main():
    # 1. التحقق من وجود المجلد المصدر
    if not os.path.isdir(source_folder):
        print(f"Error: Source folder '{source_folder}' not found.")
        return

    # 2. إنشاء ملف الأرشيف الكبير (tar.gz)
    print(f"Creating archive from {source_folder}...")
    tar_command = ['tar', '-czf', archive_name, source_folder]
    if not run_command(tar_command):
        print("Failed to create the archive. Exiting.")
        return

    # 3. تقسيم ملف الأرشيف إلى أجزاء
    print(f"Splitting archive {archive_name} into parts...")
    # تحويل حجم الجزء بالبايت إلى صيغة مفهومة لأمر split (مثال: 49M)
    max_part_size_split_format = f"{max_part_size_bytes // (1024*1024)}m"
    split_command = ['split', '-b', max_part_size_split_format, archive_name, part_prefix]
    if not run_command(split_command):
        print("Failed to split the archive. Exiting.")
        # حاول حذف ملف الأرشيف الأصلي الذي تم إنشاؤه
        if os.path.exists(archive_name):
            try:
                os.remove(archive_name)
                print(f"Cleaned up original archive: {archive_name}")
            except Exception as e:
                print(f"Error cleaning up original archive {archive_name}: {e}")
        return

    # 4. قراءة قائمة الأجزاء الناتجة
    # يستخدم glob للعثور على جميع الملفات التي تبدأ بالـ part_prefix
    part_files = sorted(glob.glob(f"{part_prefix}*"))

    if not part_files:
        print(f"Error: No part files found starting with '{part_prefix}'. Something went wrong with splitting.")
        # حاول حذف ملف الأرشيف الأصلي الذي تم إنشاؤه
        if os.path.exists(archive_name):
            try:
                os.remove(archive_name)
                print(f"Cleaned up original archive: {archive_name}")
            except Exception as e:
                print(f"Error cleaning up original archive {archive_name}: {e}")
        return

    print(f"Found {len(part_files)} part files: {part_files}")

    # 5. إرسال كل جزء إلى تليجرام
    print("Starting to send part files to Telegram...")
    all_sent_successfully = True
    for part_file in part_files:
        success = await send_document_to_telegram(part_file)
        if not success:
            # إذا فشل إرسال أي جزء، قد ترغب في التوقف أو المتابعة مع تسجيل الفشل
            print(f"Warning: Failed to send part file {part_file}. Continuing with others.")
            all_sent_successfully = False
        # أضف تأخيرا قصيرا بين الإرسالات لتجنب إغراق API
        await asyncio.sleep(1) # تأخير ثانية واحدة بين كل إرسال


    # 6. حذف الملف الأصلي والأجزاء بعد محاولة الإرسال
    print("Cleaning up files...")
    # حذف ملف الأرشيف الأصلي
    if os.path.exists(archive_name):
        try:
            os.remove(archive_name)
            print(f"Deleted original archive: {archive_name}")
        except Exception as e:
            print(f"Error deleting original archive {archive_name}: {e}")

    # حذف الأجزاء
    for part_file in part_files:
        # نحذف الجزء فقط إذا كان موجودًا (ربما تم حذفه بالفعل في دالة الإرسال إذا نجح)
        if os.path.exists(part_file):
            try:
                os.remove(part_file)
                print(f"Deleted part file: {part_file}")
            except Exception as e:
                print(f"Error deleting part file {part_file}: {e}")

    if all_sent_successfully:
        print("All part files were attempted to be sent. Please verify on Telegram.")
    else:
        print("Some part files may have failed to send. Please check the logs and Telegram.")


# تشغيل الحدث غير المتزامن
if __name__ == "__main__":
    asyncio.run(main())

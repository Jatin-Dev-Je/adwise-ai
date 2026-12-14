from io import BytesIO
import subprocess

import imageio_ffmpeg
from PIL import Image
from app.creatives import video_evidence
from test_adwise import setup


def test_creative_image_copy_private_and_cached(setup):
    client, other, base = setup
    png = BytesIO()
    Image.new("RGB",(480,320),(25,105,70)).save(png,format="PNG")
    response=client.post(base+"/creatives",files={"file":("test.png",png.getvalue(),"image/png")})
    assert response.status_code == 200,response.text
    image=response.json()
    assert image["width"] == 480
    assert image["approval"] == "unverified"
    assert image["observations"][0]["location"]["box"] == [0,0,1,1]
    cached=client.post(base+"/creatives",files={"file":("duplicate.png",png.getvalue(),"image/png")})
    assert cached.json()["id"] == image["id"]
    asset_url=base+"/creatives/"+image["id"]+"/content"
    assert other.get(asset_url).status_code == 404
    assert client.get(asset_url).headers["content-type"] == "image/jpeg"
    copy=client.post(base+"/creatives/copy",json={"name":"Weekend","text":"Buy now for ₹499. 15% off!"})
    assert copy.status_code == 200,copy.text
    for observation in copy.json()["observations"]:
        loc=observation["location"]
        assert copy.json()["copy"][loc["start_char"]:loc["end_char"]] == observation["value"]


def test_video_served_window_and_audio(tmp_path):
    file = tmp_path/"synthetic.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-f","lavfi",
                    "-i","color=c=blue:s=120x80:r=12","-f","lavfi","-i","sine=frequency=440",
                    "-t","2","-threads","2","-pix_fmt","yuv420p",str(file)],check=True,timeout=12)
    poster,observation=video_evidence(file.read_bytes(),250,1500)
    assert poster.startswith(b"\xff\xd8")
    assert observation["audio_samples_present"] is True
    assert observation["semantic_status"] == "review_required"
    assert all(250<=item["location"]["timestamp_ms"]<1500 for item in observation["observations"]
               if item["kind"]=="sampled_frame")

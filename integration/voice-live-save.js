     const through=lastSave?prior?.notebookThrough:null
     const confirmed=through==null?[]:(prior.lessonFacts||[]).filter(f=>f.start<=through)
     const changes={transcript,lessonFacts:[...confirmed,...voiceFacts(result.filter(v=>through==null||v.start>through))]}
     if(!lastSave)Object.assign(changes,{notebookThrough:null,notebookDone:false,...(freshTake.current?{audioClips:freshTake.current,lectureNoteId:null,lessonSections:[],audioOutline:'',manualWord:false}:{})})


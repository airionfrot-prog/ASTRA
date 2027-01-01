    if(model.current&&result.length&&(msg.final||(elapsed-queued>=(queued?28:16)&&text.length-previousLength>=64))){
     const pages=planPages(result)
     for(;closed<pages.length-1;closed++)scheduleNotebook(pages.slice(0,closed+1).flat(),true)
     scheduleNotebook(result,msg.final)
     queued=elapsed;previousLength=text.length
    }

